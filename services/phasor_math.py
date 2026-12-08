"""Auditable, side-effect-free helpers for measured three-phase phasors."""
from __future__ import annotations

import math
from collections.abc import Sequence


# Keep acceptance criteria in named constants so field tolerances are explicit.
PF_TOLERANCE = 0.05
APPARENT_POWER_ABS_TOLERANCE_KVA = 0.05
APPARENT_POWER_REL_TOLERANCE = 0.20
MIN_APPARENT_POWER_KVA = 0.05
SEQUENCE_ANGLE_TOLERANCE_DEG = 25.0
STABILITY_ANGLE_TOLERANCE_DEG = 20.0
PQ_ANGLE_TOLERANCE_DEG = 20.0
MIN_WAVEFORM_PEAK_TO_PEAK = 1.0
MIN_WAVEFORM_FUNDAMENTAL_PEAK = 3.0
MIN_WAVEFORM_SNR_DB = 10.0


def normalize_angle(angle: float) -> float:
    """Normalize degrees to [-180, 180)."""
    return (angle + 180.0) % 360.0 - 180.0


def normalize_angle_360(angle: float) -> float:
    """Normalize degrees to [0, 360), as used for a phase referenced to L1."""
    return angle % 360.0


def angular_distance(a: float, b: float) -> float:
    return abs(normalize_angle(a - b))


def fundamental_rms(total_rms: float | None, thd_percent: float | None) -> float | None:
    """Estimate fundamental RMS from total RMS and THD expressed in percent."""
    if (total_rms is None or thd_percent is None
            or not math.isfinite(total_rms) or not math.isfinite(thd_percent)
            or total_rms < 0 or thd_percent < 0):
        return None
    return total_rms / math.sqrt(1.0 + (thd_percent / 100.0) ** 2)


def power_angle_from_pq(p_kw: float | None, q_kvar: float | None) -> float | None:
    """Return φ=atan2(Q,P), preserving all four quadrants."""
    if (p_kw is None or q_kvar is None
            or not math.isfinite(p_kw) or not math.isfinite(q_kvar)
            or (p_kw == 0 and q_kvar == 0)):
        return None
    return normalize_angle(math.degrees(math.atan2(q_kvar, p_kw)))


def angle_from_pq(p_kw: float | None, q_kvar: float | None) -> float | None:
    """Candidate current Δφ when positive Q is defined as inductive/lagging."""
    phi = power_angle_from_pq(p_kw, q_kvar)
    return normalize_angle(-phi) if phi is not None else None


def absolute_current_angle(voltage_angle: float, relative_angle: float) -> float:
    return normalize_angle(voltage_angle + relative_angle)


def apparent_power_from_pq(p_kw: float | None, q_kvar: float | None) -> float | None:
    if (p_kw is None or q_kvar is None
            or not math.isfinite(p_kw) or not math.isfinite(q_kvar)):
        return None
    return math.hypot(p_kw, q_kvar)


def signed_power_factor_from_pq(p_kw: float | None, q_kvar: float | None) -> float | None:
    apparent = apparent_power_from_pq(p_kw, q_kvar)
    if apparent is None or apparent == 0 or p_kw is None:
        return None
    return p_kw / apparent


def power_factor_from_pq(p_kw: float | None, q_kvar: float | None) -> float | None:
    """Absolute displacement-PF candidate derived from P and Q."""
    signed = signed_power_factor_from_pq(p_kw, q_kvar)
    return abs(signed) if signed is not None else None


def pf_is_valid(value: float | None) -> bool:
    return value is not None and math.isfinite(value) and abs(value) <= 1.0 + 1e-6


def values_match(a: float | None, b: float | None, tolerance: float) -> bool | None:
    if a is None or b is None or not math.isfinite(a) or not math.isfinite(b):
        return None
    return abs(a - b) <= tolerance


def pf_matches(a: float | None, b: float | None, tolerance: float = PF_TOLERANCE) -> bool | None:
    if not pf_is_valid(a) or not pf_is_valid(b):
        return None
    return abs(abs(a) - abs(b)) <= tolerance


def decode_waveform_phase(registers: Sequence[int] | None,
                          minimum_amplitude: float = MIN_WAVEFORM_FUNDAMENTAL_PEAK,
                          minimum_snr_db: float = MIN_WAVEFORM_SNR_DB) -> tuple[float, float] | None:
    """Decode 128 byte samples from 64 big-endian Modbus registers.

    Returns (fundamental phase in degrees, fundamental peak amplitude in
    byte-count units). The phase is rejected for a flat/noise-only waveform.
    """
    if registers is None or len(registers) < 64:
        return None
    if any(not isinstance(word, int) or not 0 <= word <= 0xFFFF for word in registers[:64]):
        return None
    samples = [byte for word in registers[:64] for byte in (word >> 8, word & 0xFF)]
    if len(samples) != 128:
        return None
    mean = sum(samples) / len(samples)
    centered = [value - mean for value in samples]
    peak_to_peak = max(samples) - min(samples)
    if peak_to_peak < MIN_WAVEFORM_PEAK_TO_PEAK:
        return None
    real = 0.0
    imag = 0.0
    cos_basis = []
    sin_basis = []
    for index, value in enumerate(centered):
        radians = 2.0 * math.pi * index / len(centered)
        c, s = math.cos(radians), math.sin(radians)
        cos_basis.append(c); sin_basis.append(s)
        real += value * c
        imag -= value * s
    peak = 2.0 * math.hypot(real, imag) / len(centered)
    if not math.isfinite(peak) or peak < minimum_amplitude:
        return None
    model_cos = 2.0 * real / len(centered)
    model_sin = -2.0 * imag / len(centered)
    residual_rms = math.sqrt(sum(
        (sample - model_cos * c - model_sin * s) ** 2
        for sample, c, s in zip(centered, cos_basis, sin_basis)
    ) / len(centered))
    fundamental_rms_value = peak / math.sqrt(2.0)
    snr_db = 20.0 * math.log10(fundamental_rms_value / max(residual_rms, 1e-9))
    if snr_db < minimum_snr_db:
        return None
    phase = normalize_angle(math.degrees(math.atan2(imag, real)))
    return phase, peak


def waveform_dft_metrics(registers: Sequence[int] | None) -> dict | None:
    """Return auditable DFT diagnostics for one 64-register/128-sample channel.

    This uses the same one-bin fundamental DFT, byte order, DC removal and
    angle convention as :func:`decode_waveform_phase`. The existing voltage
    calculation remains the compatibility/acceptance reference.
    """
    if registers is None or len(registers) != 64:
        return None
    if any(not isinstance(word, int) or not 0 <= word <= 0xFFFF for word in registers):
        return None
    samples = [byte for word in registers for byte in (word >> 8, word & 0xFF)]
    mean = sum(samples) / len(samples)
    centered = [float(value) - mean for value in samples]
    real = imag = 0.0
    model_cos_values = []
    model_sin_values = []
    for index, value in enumerate(centered):
        radians = 2.0 * math.pi * index / len(centered)
        cosine, sine = math.cos(radians), math.sin(radians)
        real += value * cosine
        imag -= value * sine
    peak = 2.0 * math.hypot(real, imag) / len(centered)
    model_cos = 2.0 * real / len(centered)
    model_sin = -2.0 * imag / len(centered)
    for index in range(len(centered)):
        radians = 2.0 * math.pi * index / len(centered)
        model_cos_values.append(math.cos(radians))
        model_sin_values.append(math.sin(radians))
    residual_rms = math.sqrt(sum(
        (sample - model_cos * cosine - model_sin * sine) ** 2
        for sample, cosine, sine in zip(centered, model_cos_values, model_sin_values)
    ) / len(centered))
    fundamental_rms_value = peak / math.sqrt(2.0)
    snr_db = 20.0 * math.log10(fundamental_rms_value / max(residual_rms, 1e-9)) if peak > 0 else None
    legacy = decode_waveform_phase(registers, minimum_amplitude=0.0, minimum_snr_db=-120.0)
    return {
        "sample_count": len(samples),
        "samples": samples,
        "centered_samples": centered,
        "dc_offset": mean,
        "phase_deg": legacy[0] if legacy is not None else None,
        "fundamental_peak": peak,
        "fundamental_rms": fundamental_rms_value,
        "residual_rms": residual_rms,
        "snr_db": snr_db,
        "peak_to_peak": max(samples) - min(samples),
    }


def six_channel_phasor(
    voltage_registers: dict[str, Sequence[int] | None] | None,
    current_registers: dict[str, Sequence[int] | None] | None,
    minimum_amplitude: float = MIN_WAVEFORM_FUNDAMENTAL_PEAK,
    minimum_snr_db: float = MIN_WAVEFORM_SNR_DB,
    maximum_residual_rms: float | None = None,
) -> dict:
    """Analyze six independent channels without assuming cross-channel sync.

    The DFT phase values are candidates relative to each buffer's sample
    origin. Cross-channel and cross-group results are explicitly preliminary
    until a common waveform timebase/latch is confirmed.
    """
    voltage_registers = voltage_registers or {}
    current_registers = current_registers or {}
    channels: dict[str, dict] = {}
    for signal, source in (("U", voltage_registers), ("I", current_registers)):
        for phase in ("L1", "L2", "L3"):
            metrics = waveform_dft_metrics(source.get(phase))
            if metrics is None:
                channels[f"{signal}_{phase}"] = {
                    "valid": False, "status": "недостоверный", "reason": "нет полного блока из 64 регистров"
                }
                continue
            quality_reason = waveform_quality_reason(
                source.get(phase), minimum_amplitude=minimum_amplitude, minimum_snr_db=minimum_snr_db
            )
            if (quality_reason is None and maximum_residual_rms is not None
                    and metrics["residual_rms"] > maximum_residual_rms):
                quality_reason = "остаточный сигнал выше заданного порога"
            metrics["valid"] = quality_reason is None
            metrics["status"] = "предварительный" if metrics["valid"] else "недостоверный"
            metrics["reason"] = quality_reason or "качество DFT прошло настроенные пороги"
            channels[f"{signal}_{phase}"] = metrics

    def angle(key: str) -> float | None:
        result = channels.get(key, {})
        value = result.get("phase_deg")
        return normalize_angle_360(value) if result.get("valid") and value is not None else None

    voltage_angles = [angle(f"U_{phase}") for phase in ("L1", "L2", "L3")]
    current_angles = [angle(f"I_{phase}") for phase in ("L1", "L2", "L3")]
    u_reference = voltage_angles[0]
    i_reference = current_angles[0]
    voltage_relative = [normalize_angle(value - u_reference) if value is not None and u_reference is not None else None
                        for value in voltage_angles]
    current_relative = [normalize_angle(value - i_reference) if value is not None and i_reference is not None else None
                        for value in current_angles]
    voltage_absolute = [normalize_angle_360(value - u_reference)
                        if value is not None and u_reference is not None else None for value in voltage_angles]
    current_absolute = [normalize_angle_360(value - u_reference)
                        if value is not None and u_reference is not None else None for value in current_angles]
    current_to_voltage = [normalize_angle(i - u) if i is not None and u is not None else None
                          for i, u in zip(current_absolute, voltage_absolute)]
    if voltage_absolute[0] is not None:
        voltage_absolute[0] = 0.0
        voltage_relative[0] = 0.0
    return {
        "channels": channels,
        "voltage_dft_angles": voltage_angles,
        "current_dft_angles": current_angles,
        "voltage_relative_angles": voltage_relative,
        "current_relative_angles": current_relative,
        "voltage_absolute_angles": voltage_absolute,
        "current_absolute_angles": current_absolute,
        "current_to_voltage_angles": current_to_voltage,
        "timebase_confirmed": False,
        "synchronization_confirmed": False,
        "voltage_group_status": "предварительный" if all(v is not None for v in voltage_relative) else "недостоверный",
        "current_group_status": "предварительный" if all(v is not None for v in current_relative) else "недостоверный",
        "current_absolute_status": "предварительный" if all(v is not None for v in current_absolute) else "недостоверный",
        "current_to_voltage_status": "предварительный" if all(v is not None for v in current_to_voltage) else "недостоверный",
    }


def waveform_quality_reason(registers: Sequence[int] | None,
                            minimum_amplitude: float = MIN_WAVEFORM_FUNDAMENTAL_PEAK,
                            minimum_snr_db: float = MIN_WAVEFORM_SNR_DB) -> str | None:
    if registers is None or len(registers) < 64:
        return "осциллограмма отсутствует"
    result = decode_waveform_phase(registers, minimum_amplitude=0.0, minimum_snr_db=-120.0)
    if result is None:
        return "осциллограмма плоская или повреждена"
    if result[1] < minimum_amplitude:
        return "низкая амплитуда основной гармоники"
    if decode_waveform_phase(registers, minimum_amplitude=minimum_amplitude,
                             minimum_snr_db=minimum_snr_db) is None:
        return "низкое отношение сигнал/шум осциллограммы"
    return None


def phase_angles_from_waveforms(registers: Sequence[int] | None,
                                minimum_amplitude: float = MIN_WAVEFORM_FUNDAMENTAL_PEAK,
                                minimum_snr_db: float = MIN_WAVEFORM_SNR_DB) -> tuple[list[float | None], list[float | None]]:
    """Decode three adjacent 128-point waveforms stored at 64 words each."""
    if registers is None or len(registers) < 192:
        return [None, None, None], [None, None, None]
    decoded = [decode_waveform_phase(registers[start:start + 64], minimum_amplitude,
                                     minimum_snr_db) for start in (0, 64, 128)]
    return ([value[0] if value else None for value in decoded],
            [value[1] if value else None for value in decoded])


def three_phase_phasor(channel_registers: Sequence[Sequence[int] | None] | None,
                       minimum_amplitude: float = MIN_WAVEFORM_FUNDAMENTAL_PEAK,
                       minimum_snr_db: float = MIN_WAVEFORM_SNR_DB) -> dict:
    """Analyze three independent 64-register phase captures using the DFT fundamental.

    Each register contains two samples in network byte order (high byte first).
    Absolute channel angles are retained, while the display angles are referenced
    to L1 and normalized to [0, 360). The result never invents missing angles.
    """
    if channel_registers is None or len(channel_registers) != 3:
        channel_registers = (None, None, None)
    decoded = [
        decode_waveform_phase(channel, minimum_amplitude, minimum_snr_db)
        if channel is not None and len(channel) == 64 else None
        for channel in channel_registers
    ]
    absolute = [normalize_angle_360(value[0]) if value else None for value in decoded]
    amplitudes = [value[1] if value else None for value in decoded]
    reference = absolute[0]
    relative = [normalize_angle_360(value - reference) if value is not None and reference is not None else None
                for value in absolute]
    if relative[0] is not None:
        relative[0] = 0.0
    ideals = (0.0, 240.0, 120.0)
    deviations = [normalize_angle(value - ideal) if value is not None else None
                  for value, ideal in zip(relative, ideals)]
    interphase = [
        normalize_angle_360(relative[(index + 1) % 3] - relative[index])
        if relative[index] is not None and relative[(index + 1) % 3] is not None else None
        for index in range(3)
    ]
    return {
        "absolute_angles": absolute,
        "relative_angles": relative,
        "amplitudes": amplitudes,
        "deviations_from_ideal": deviations,
        "interphase_angles": interphase,
        "valid": all(value is not None for value in relative),
    }


def phase_sequence(angles: Sequence[float | None], tolerance: float = SEQUENCE_ANGLE_TOLERANCE_DEG) -> str:
    if len(angles) != 3 or any(value is None or not math.isfinite(value) for value in angles):
        return "Недостаточно данных"
    first = angles[0]
    d2 = normalize_angle(angles[1] - first)
    d3 = normalize_angle(angles[2] - first)
    direct = angular_distance(d2, -120.0) <= tolerance and angular_distance(d3, 120.0) <= tolerance
    reverse = angular_distance(d2, 120.0) <= tolerance and angular_distance(d3, -120.0) <= tolerance
    if direct:
        return "Прямая"
    if reverse:
        return "Обратная"
    return "Несоответствие"


def is_angle_stable(samples: Sequence[float], tolerance: float = STABILITY_ANGLE_TOLERANCE_DEG) -> bool:
    """Require three consecutive samples within a circular angular window."""
    if len(samples) < 3:
        return False
    last = list(samples)[-3:]
    return all(angular_distance(left, right) <= tolerance
               for index, left in enumerate(last) for right in last[index + 1:])


def infer_q_sign_convention(q_values: Sequence[float | None], deltas: Sequence[float | None]) -> str:
    """Infer whether positive Q tracks lagging current using measured waveforms."""
    votes = []
    for q, delta in zip(q_values, deltas):
        if q is None or delta is None or not math.isfinite(q) or not math.isfinite(delta):
            continue
        if abs(q) < 0.02 or abs(delta) < 10.0 or abs(delta) > 170.0:
            continue
        votes.append(q * delta < 0)  # conventional: +Q and lagging Δφ<0
    if not votes or len(set(votes)) != 1:
        return "Не определено"
    return "Q+ = отставание" if votes[0] else "Q+ = опережение"

