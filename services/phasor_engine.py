"""Orchestrate decoding, timebase checks, LS fits and confidence labels."""
from __future__ import annotations

import math
import struct
from collections import deque
from collections.abc import Mapping, Sequence

from services.phasor_calculator import fit_fundamental, wrap_degrees
from services.phasor_model import ChannelMeasurement, PhasorGroup, PhasorSnapshot
from services.phasor_quality import QualityThresholds, assess_quality
from services.phasor_sources import (
    COMPENSATION_CURRENT_PHASE_WAVEFORM_ADDRESSES, COMPENSATION_CURRENT_RMS_REGISTERS,
    GRID_CURRENT_PHASE_WAVEFORM_ADDRESSES, GRID_CURRENT_RMS_REGISTERS,
    GRID_FREQUENCY_REGISTERS, LOAD_CURRENT_PHASE_WAVEFORM_ADDRESSES,
    LOAD_CURRENT_RMS_REGISTERS, VOLTAGE_PHASE_WAVEFORM_ADDRESSES, VOLTAGE_RMS_REGISTERS,
    decode_ct_location,
)
from services.phasor_timebase import SAMPLE_RATE_HZ, validate_timebase
from services.waveform_decoder import decode_registers

PHASES = ("L1", "L2", "L3")
def _float32(registers: Sequence[int | None] | None, address: int) -> float | None:
    if registers is None or address < 0 or len(registers) <= address + 1:
        return None
    try:
        value = struct.unpack(">f", struct.pack(">HH", int(registers[address]), int(registers[address + 1])))[0]
    except (ValueError, TypeError, OverflowError, struct.error):
        return None
    return value if math.isfinite(value) and abs(value) < 1e9 else None


def _frequency_map(bundle: Mapping) -> dict[str, float | None]:
    supplied = bundle.get("frequency_by_phase")
    if isinstance(supplied, Mapping):
        return {phase: _finite_positive(supplied.get(phase)) for phase in PHASES}
    registers = bundle.get("analog_registers")
    if registers is not None:
        return {phase: _finite_positive(_float32(registers, address))
                for phase, address in zip(PHASES, GRID_FREQUENCY_REGISTERS)}
    words = bundle.get("frequency_by_phase_registers") or bundle.get("frequency_registers")
    if words is None or len(words) < 6:
        return {phase: None for phase in PHASES}
    return {phase: _finite_positive(_float32(words, index * 2))
            for index, phase in enumerate(PHASES)}


def _finite_positive(value) -> float | None:
    try:
        number = float(value)
        return number if math.isfinite(number) and number > 0 else None
    except (TypeError, ValueError, OverflowError):
        return None


def _finite_nonnegative(value) -> float | None:
    try:
        number = float(value)
        return number if math.isfinite(number) and number >= 0 else None
    except (TypeError, ValueError, OverflowError):
        return None


def _rms_map(bundle: Mapping, signal: str, ct_side: str | None) -> dict[str, float | None]:
    explicit = bundle.get("phasor_rms") or {}
    if signal == "U":
        values = explicit.get("voltage")
        addresses = VOLTAGE_RMS_REGISTERS
    elif signal == "I":
        values = explicit.get("current")
        addresses = GRID_CURRENT_RMS_REGISTERS if ct_side == "grid" else LOAD_CURRENT_RMS_REGISTERS
    else:
        values = explicit.get("compensation")
        addresses = COMPENSATION_CURRENT_RMS_REGISTERS
    if values is not None:
        return {phase: _finite_nonnegative(values[index])
                for index, phase in enumerate(PHASES)}
    registers = bundle.get("analog_registers")
    return {phase: _finite_nonnegative(_float32(registers, address))
            for phase, address in zip(PHASES, addresses)}


class PhasorEngine:
    """Pure waveform pipeline plus bounded cross-cycle phase-stability history."""

    def __init__(self, sample_rate_hz: float = SAMPLE_RATE_HZ,
                 quality_thresholds: QualityThresholds | None = None,
                 stability_tolerance_deg: float = 5.0):
        self.sample_rate_hz = float(sample_rate_hz)
        self.quality_thresholds = quality_thresholds or QualityThresholds()
        self.stability_tolerance_deg = float(stability_tolerance_deg)
        self._history: dict[str, deque[float]] = {}
        self._last_cycle: int | str | None = None

    def process_capture(self, bundle: Mapping) -> PhasorSnapshot:
        ct_registers = tuple(bundle.get("ct_location_registers") or ())
        ct_side = bundle.get("ct_side") or decode_ct_location(ct_registers)
        if ct_side not in ("grid", "load"):
            ct_side = None
        frequencies = _frequency_map(bundle)
        frequency_interval = tuple(bundle.get("frequency_read_at") or (None, None))
        if len(frequency_interval) < 2:
            frequency_interval = (None, None)
        else:
            frequency_interval = frequency_interval[:2]
        voltage_raw = bundle.get("voltage_waveforms_by_phase") or {}
        selected_current = bundle.get("current_waveforms_by_phase") or {}
        comp_raw = bundle.get("compensation_current_waveforms_by_phase") or {}
        reads = bundle.get("phasor_channel_reads") or {}
        if not selected_current:
            selected_current = bundle.get("load_current_waveforms_by_phase") or {}

        voltage = self._analyze_group("U", voltage_raw, VOLTAGE_PHASE_WAVEFORM_ADDRESSES,
                                      _rms_map(bundle, "U", ct_side), frequencies, reads,
                                      frequency_interval, synchronized=True)
        if ct_side == "grid":
            current_addresses = GRID_CURRENT_PHASE_WAVEFORM_ADDRESSES
            current_source = bundle.get("current_source") or "Grid Current"
        elif ct_side == "load":
            current_addresses = LOAD_CURRENT_PHASE_WAVEFORM_ADDRESSES
            current_source = bundle.get("current_source") or "Load Current"
        else:
            current_addresses = (None, None, None)
            current_source = ""
        current = self._analyze_group("I", selected_current, current_addresses,
                                      _rms_map(bundle, "I", ct_side), frequencies, reads,
                                      frequency_interval, synchronized=False,
                                      unavailable_reason="Не удалось определить положение ТТ" if ct_side is None else None,
                                      label=current_source)
        compensation = self._analyze_group(
            "Comp", comp_raw, COMPENSATION_CURRENT_PHASE_WAVEFORM_ADDRESSES,
            _rms_map(bundle, "Comp", ct_side), frequencies, reads, frequency_interval,
            synchronized=False, label="Compensation Current")

        cycle = bundle.get("phasor_capture_cycle", bundle.get("phasor_cycle_number"))
        if cycle is not None and cycle != self._last_cycle:
            self._last_cycle = cycle
            self._record_stability("U", voltage)
            self._record_stability("I", current)
            self._record_stability("Comp", compensation)
        voltage = self._with_stability("U", voltage)
        current = self._with_stability("I", current)
        compensation = self._with_stability("Comp", compensation)

        ct_interval = tuple(bundle.get("ct_location_read_at") or (None, None))
        if len(ct_interval) < 2:
            ct_interval = (None, None)
        else:
            ct_interval = ct_interval[:2]
        return PhasorSnapshot(
            cycle=cycle, device_ip=bundle.get("device_ip"),
            measured_at=bundle.get("waveform_measured_at", bundle.get("measured_at")),
            sample_rate_hz=self.sample_rate_hz, ct_location=ct_side,
            ct_location_registers=ct_registers, ct_location_read_at=ct_interval,
            frequencies_hz=frequencies, frequency_read_at=frequency_interval,
            voltage=voltage, current=current, compensation=compensation,
            i_over_u_status="Предварительный: общая временная привязка токов и напряжений не подтверждена",
            read_diagnostics=dict(bundle.get("phasor_read_diagnostics") or {}),
        )

    def _analyze_group(self, signal: str, registers_by_phase: Mapping,
                       addresses: Sequence[int | None], rms_by_phase: Mapping,
                       frequencies: Mapping, reads: Mapping,
                       frequency_interval: Sequence[float | None], *,
                       synchronized: bool, unavailable_reason: str | None = None,
                       label: str = "") -> PhasorGroup:
        channels = {}
        for index, phase in enumerate(PHASES):
            address = addresses[index]
            raw = registers_by_phase.get(phase) if isinstance(registers_by_phase, Mapping) else None
            raw = list(raw) if raw is not None else None
            key = f"{signal}_{phase}"
            metadata = dict(reads.get(key) or {})
            samples = decode_registers(raw)
            frequency = frequencies.get(phase)
            if samples is None:
                fit = {"valid": False, "phase_deg": None, "phase_candidate_deg": None,
                       "reason": "канал не прочитан: нужны ровно 64 регистра"}
                timebase = {"valid": False, "reason": fit["reason"], "sample_count": 0,
                            "sample_rate_hz": self.sample_rate_hz}
                quality = {"valid": False, "status": "недостоверный", "reason": fit["reason"]}
                sample_tuple = ()
            elif frequency is None:
                fit = {"valid": False, "phase_deg": None, "phase_candidate_deg": None,
                       "reason": "частота сети не получена из регистров"}
                sample_tuple = tuple(samples)
                timebase = validate_timebase(samples, None, self.sample_rate_hz,
                                             self.quality_thresholds.period_tolerance_samples)
                quality = {"valid": False, "status": "недостоверный", "reason": fit["reason"]}
            else:
                sample_tuple = tuple(samples)
                timebase = validate_timebase(samples, frequency, self.sample_rate_hz,
                                             self.quality_thresholds.period_tolerance_samples)
                fit = fit_fundamental(samples, frequency, self.sample_rate_hz)
                quality = assess_quality(fit, timebase, self.quality_thresholds)
            if unavailable_reason:
                quality = {"valid": False, "status": "недостоверный", "reason": unavailable_reason}
            if address is not None:
                frequency_mid = _midpoint(frequency_interval)
                read_mid = _midpoint((metadata.get("sent_at"), metadata.get("received_at")))
                metadata["frequency_to_waveform_delta_ms"] = (
                    round((read_mid - frequency_mid) * 1000.0, 3)
                    if read_mid is not None and frequency_mid is not None else None)
            candidate = fit.get("phase_candidate_deg", fit.get("phase_deg"))
            angle = candidate if quality.get("valid") else None
            status = quality.get("status", "недостоверный")
            if signal in ("I", "Comp") and angle is not None:
                status = "предварительный · синхронность не подтверждена"
            if angle is not None and quality.get("confidence") == "низкая":
                status = "низкая достоверность · слабый сигнал"
            channels[key] = ChannelMeasurement(
                key=key, signal=signal, phase=phase_name_from_index(index),
                register_address=int(address or 0), raw_registers=tuple(raw or ()),
                samples=sample_tuple, rms=rms_by_phase.get(phase_name_from_index(index)),
                frequency_hz=frequency, read_metadata=metadata,
                frequency_read_at=tuple(frequency_interval[:2]), timebase=timebase,
                fit=fit, quality=quality, phase_absolute_deg=angle,
                phase_relative_deg=None, angle_status=status)
        by_phase = {channel.phase: channel for channel in channels.values()}
        l1 = by_phase["L1"]
        relative = {}
        for phase in PHASES:
            channel = by_phase[phase]
            relative[phase] = (wrap_degrees(channel.phase_absolute_deg - l1.phase_absolute_deg)
                               if channel.phase_absolute_deg is not None and l1.phase_absolute_deg is not None
                               else None)
        by_phase = {phase: _replace_relative(channel, relative[phase]) for phase, channel in by_phase.items()}
        valid_channels = [by_phase[p].quality.get("valid") for p in PHASES]
        complete = all(valid_channels)
        if not complete and unavailable_reason:
            reason = unavailable_reason
        elif not complete:
            failed = [f"{p}: {by_phase[p].quality.get('reason')}" for p in PHASES
                      if not by_phase[p].quality.get("valid")]
            reason = "; ".join(failed)
        else:
            reason = "U sync по данным производителя" if signal == "U" else "каналы читаются последовательно; синхронность не подтверждена"
        status = "предварительный" if complete else "недостоверный"
        if not synchronized and complete:
            status = "предварительный · захваты последовательные"
        interphase = {"L1-L2": relative["L2"], "L1-L3": relative["L3"],
                      "L2-L3": (wrap_degrees(by_phase["L3"].phase_absolute_deg - by_phase["L2"].phase_absolute_deg)
                                if by_phase["L2"].phase_absolute_deg is not None
                                and by_phase["L3"].phase_absolute_deg is not None else None)}
        title = label or ("Grid Voltage" if signal == "U" else "Current" if signal == "I" else "Compensation Current")
        if signal == "I" and not label:
            title = "Ток по CT Location"
        return PhasorGroup(name=title, channels=by_phase, relative_angles_deg=relative,
                           interphase_angles_deg=interphase, synchronized=synchronized,
                           status=status, reason=reason)

    def _record_stability(self, signal: str, group: PhasorGroup):
        for phase, angle in group.relative_angles_deg.items():
            if angle is None:
                self._history.pop(f"{signal}_{phase}", None)
                continue
            history = self._history.setdefault(f"{signal}_{phase}", deque(maxlen=3))
            history.append(angle)

    def _with_stability(self, signal: str, group: PhasorGroup) -> PhasorGroup:
        histories = [self._history.get(f"{signal}_{phase}", ()) for phase in PHASES]
        if not all(len(history) == 3 for history in histories):
            stable = None
        else:
            stable = all(abs(wrap_degrees(a - b)) <= self.stability_tolerance_deg
                         for history in histories for i, a in enumerate(history)
                         for b in list(history)[i + 1:])
        if stable is not True:
            state = ("межцикловая стабильность не подтверждена: нужно 3 последовательных захвата"
                     if stable is None else
                     f"угол меняется больше допуска {self.stability_tolerance_deg:g}°")
            channels = {phase: _replace_angles(channel, None, None,
                         f"предварительный · {state}")
                        for phase, channel in group.channels.items()}
            return PhasorGroup(group.name, channels,
                               {phase: None for phase in PHASES},
                               {key: None for key in group.interphase_angles_deg},
                               group.synchronized, "предварительный · стабильность не подтверждена",
                               f"{group.reason}; {state}", stable)
        return PhasorGroup(group.name, group.channels, group.relative_angles_deg,
                           group.interphase_angles_deg, group.synchronized,
                           group.status, group.reason, stable)


def _midpoint(interval: Sequence[float | None] | None) -> float | None:
    if interval is None or len(interval) < 2 or interval[0] is None or interval[1] is None:
        return None
    try:
        a, b = float(interval[0]), float(interval[1])
        return (a + b) / 2 if math.isfinite(a) and math.isfinite(b) and b >= a else None
    except (TypeError, ValueError, OverflowError):
        return None


def phase_name_from_index(index: int) -> str:
    return PHASES[index]


def _replace_relative(channel: ChannelMeasurement, angle: float | None) -> ChannelMeasurement:
    values = channel.to_dict()
    values["phase_relative_deg"] = angle
    return ChannelMeasurement(**values)


def _replace_angles(channel: ChannelMeasurement, absolute: float | None,
                    relative: float | None, status: str) -> ChannelMeasurement:
    values = channel.to_dict()
    values.update(phase_absolute_deg=absolute, phase_relative_deg=relative, angle_status=status)
    return ChannelMeasurement(**values)
