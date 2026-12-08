"""Experimental least-squares sinusoidal fits for raw AHF waveform samples.

This module reports estimates and quality metrics only. It does not scale raw
Uint8 samples to physical units or claim manufacturer-certified phase values.
"""
from __future__ import annotations

import math
from collections.abc import Sequence

from services.phasor_math import MIN_WAVEFORM_FUNDAMENTAL_PEAK, MIN_WAVEFORM_SNR_DB, decode_waveform_phase

SAMPLES_PER_SECOND = 3200.0
WINDOW_SAMPLES = 64
DEFAULT_WINDOW_PHASE_TOLERANCE_DEG = 20.0
MIN_UNIQUE_SAMPLES = 4


def wrap_degrees(angle: float) -> float:
    """Wrap an angle to [-180, 180)."""
    return (angle + 180.0) % 360.0 - 180.0


def decode_registers(registers: Sequence[int] | None) -> list[int] | None:
    """Decode exactly 64 Modbus words to 128 Uint8 samples, High Byte First."""
    if registers is None or len(registers) != 64:
        return None
    if any(not isinstance(word, int) or isinstance(word, bool) or not 0 <= word <= 0xFFFF
           for word in registers):
        return None
    return [sample for word in registers for sample in ((word >> 8) & 0xFF, word & 0xFF)]


def fit_sinusoid(samples: Sequence[int | float] | None, frequency_hz: float,
                 sample_rate_hz: float = SAMPLES_PER_SECOND,
                 sample_offset: int = 0) -> dict:
    """Fit x[n]=A*cos(w*n)+B*sin(w*n)+C and return auditable diagnostics.

    ``sample_offset`` preserves the common sample-time origin when fitting
    adjacent windows independently. A,B,C are fitted by centered normal
    equations; angle follows atan2(-B, A), as specified by the AHF TЗ.
    """
    invalid = {"valid": False, "status": "недостоверный", "reason": "нет корректных исходных данных"}
    if (samples is None or len(samples) < 8 or not math.isfinite(float(frequency_hz))
            or not math.isfinite(float(sample_rate_hz)) or frequency_hz <= 0
            or sample_rate_hz <= 0 or frequency_hz >= sample_rate_hz / 2):
        return invalid
    try:
        values = [float(value) for value in samples]
    except (TypeError, ValueError, OverflowError):
        return invalid
    if any(not math.isfinite(value) for value in values):
        return invalid

    n = len(values)
    omega = 2.0 * math.pi * frequency_hz / sample_rate_hz
    cosines = [math.cos(omega * (sample_offset + i)) for i in range(n)]
    sines = [math.sin(omega * (sample_offset + i)) for i in range(n)]
    mean_y, mean_c, mean_s = (sum(values) / n, sum(cosines) / n, sum(sines) / n)
    centered_y = [value - mean_y for value in values]
    centered_c = [value - mean_c for value in cosines]
    centered_s = [value - mean_s for value in sines]
    cc = sum(value * value for value in centered_c)
    ss = sum(value * value for value in centered_s)
    cs = sum(c * s for c, s in zip(centered_c, centered_s))
    yc = sum(y * c for y, c in zip(centered_y, centered_c))
    ys = sum(y * s for y, s in zip(centered_y, centered_s))
    determinant = cc * ss - cs * cs
    if not math.isfinite(determinant) or abs(determinant) <= 1e-12:
        return {**invalid, "reason": "частота и длина окна не позволяют разделить компоненты синуса"}
    a = (yc * ss - ys * cs) / determinant
    b = (ys * cc - yc * cs) / determinant
    c0 = mean_y - a * mean_c - b * mean_s
    fitted = [a * cosine + b * sine + c0 for cosine, sine in zip(cosines, sines)]
    residual = math.sqrt(sum((actual - estimate) ** 2 for actual, estimate in zip(values, fitted)) / n)
    sample_rms = math.sqrt(sum((value - mean_y) ** 2 for value in values) / n)
    amplitude = math.hypot(a, b)
    angle = wrap_degrees(math.degrees(math.atan2(-b, a))) if amplitude > 1e-12 else None
    residual_ratio = residual / sample_rms if sample_rms > 1e-12 else None
    explained_fraction = max(0.0, 1.0 - residual * residual / (sample_rms * sample_rms)) if sample_rms > 1e-12 else 0.0
    # A fit that explains no more variance than a DC-only model is not useful
    # as a measured angle. This is a mathematical degeneracy check, not a
    # field-tuned quality threshold.
    signal_rms = amplitude / math.sqrt(2.0)
    snr_db = (20.0 * math.log10(signal_rms / max(residual, 1e-12))
              if signal_rms > 0 else None)
    unique_sample_count = len({round(value, 6) for value in values})
    clipped_sample_count = sum(value <= 0 or value >= 255 for value in values)
    fit_useful = angle is not None and explained_fraction > 1e-9
    quality_reasons = []
    if amplitude < MIN_WAVEFORM_FUNDAMENTAL_PEAK:
        quality_reasons.append(f"амплитуда основной гармоники ниже {MIN_WAVEFORM_FUNDAMENTAL_PEAK:g} кодов")
    if snr_db is None or snr_db < MIN_WAVEFORM_SNR_DB:
        quality_reasons.append(f"SNR ниже {MIN_WAVEFORM_SNR_DB:g} дБ")
    if unique_sample_count < MIN_UNIQUE_SAMPLES:
        quality_reasons.append("недостаточно уникальных отсчётов")
    if clipped_sample_count:
        quality_reasons.append("обнаружено ограничение Uint8 по границе 0/255")
    quality_ok = fit_useful and not quality_reasons
    return {
        "valid": quality_ok,
        "status": "экспериментальный" if quality_ok else "недостоверный",
        "reason": ("модель рассчитана; точность waveform не сертифицирована" if quality_ok else
                   "; ".join(quality_reasons) if quality_reasons else
                   "синусоидальная модель не объясняет вариацию отсчётов при заданных частотах"),
        "sample_count": n, "sample_rate_hz": float(sample_rate_hz),
        "frequency_hz": float(frequency_hz), "sample_offset": int(sample_offset),
        "A": a, "B": b, "C": c0, "phase_deg": angle,
        "amplitude_peak_counts": amplitude, "sample_rms_ac_counts": sample_rms,
        "residual_rms_counts": residual, "residual_ratio": residual_ratio,
        "explained_fraction": explained_fraction, "snr_db": snr_db,
        "unique_sample_count": unique_sample_count, "clipped_sample_count": clipped_sample_count,
        "quality_valid": quality_ok,
    }


def analyze_channel(registers: Sequence[int] | None, frequency_hz: float | None,
                    sample_rate_hz: float = SAMPLES_PER_SECOND,
                    window_phase_tolerance_deg: float = DEFAULT_WINDOW_PHASE_TOLERANCE_DEG) -> dict:
    """Fit only the two documented 64-point windows and compare their phase.

    The 128-point buffer is deliberately not treated as a single period. A
    candidate phase is accepted only when the two independent windows agree
    within the caller-configurable tolerance.
    """
    samples = decode_registers(registers)
    if samples is None:
        return {"valid": False, "status": "недостоверный", "reason": "ожидались ровно 64 корректных регистра"}
    if frequency_hz is None or not math.isfinite(float(frequency_hz)) or frequency_hz <= 0:
        return {"valid": False, "status": "недостоверный", "reason": "частота сети не прочитана из регистров" , "samples": samples}
    first = fit_sinusoid(samples[:WINDOW_SAMPLES], frequency_hz, sample_rate_hz, 0)
    second = fit_sinusoid(samples[WINDOW_SAMPLES:], frequency_hz, sample_rate_hz, WINDOW_SAMPLES)
    full = fit_sinusoid(samples, frequency_hz, sample_rate_hz, 0)
    window_delta = None
    if first.get("phase_deg") is not None and second.get("phase_deg") is not None:
        window_delta = wrap_degrees(second["phase_deg"] - first["phase_deg"])
    halves_assessable = bool(first.get("quality_valid") and second.get("quality_valid")
                             and window_delta is not None)
    window_consistent = (window_delta is not None
                         and abs(window_delta) <= float(window_phase_tolerance_deg))
    fit = dict(full)
    structure_valid = bool(window_consistent) if halves_assessable else None
    valid = bool(full.get("quality_valid") and halves_assessable and window_consistent)
    reason_parts = []
    if not full.get("quality_valid"):
        reason_parts.append("вся выборка 128 точек: " + str(full.get("reason", "качество не прошло")))
    if not first.get("quality_valid") or not second.get("quality_valid"):
        reason_parts.append("одна из половин буфера не прошла проверку качества")
    if not window_consistent:
        reason_parts.append("фазы первых и следующих 64 отсчётов не согласуются с временной моделью")
    fit.update({"valid": valid,
                "status": "экспериментальный" if valid
                else "недостоверный",
                "reason": ("128-точечная модель и обе половины согласуются; точность waveform не сертифицирована"
                           if valid else "; ".join(reason_parts)),
                "phase_candidate_deg": full.get("phase_deg"),
                "phase_deg": full.get("phase_deg") if valid else None,
                "sample_count": len(samples), "samples": samples,
                "first_window": first, "second_window": second,
                "full_fit": full,
                "window_phase_delta_deg": window_delta,
                "window_phase_tolerance_deg": float(window_phase_tolerance_deg),
                "structure_valid": structure_valid,
                "expected_period_ms": 1000.0 / float(frequency_hz),
                "expected_cycles_in_buffer": len(samples) * float(frequency_hz) / float(sample_rate_hz),
                "buffer_duration_ms": len(samples) * 1000.0 / float(sample_rate_hz),
                "legacy_single_period_phase_deg": (decode_waveform_phase(
                    registers, minimum_amplitude=0.0, minimum_snr_db=-120.0) or (None, None))[0]})
    return fit


def analyze_three_phase(registers_by_phase: dict[str, Sequence[int] | None],
                        frequency_by_phase: dict[str, float | None], *,
                        sample_rate_hz: float = SAMPLES_PER_SECOND,
                        synchronization_confirmed: bool = False,
                        window_consistency_tolerance_deg: float = DEFAULT_WINDOW_PHASE_TOLERANCE_DEG) -> dict:
    """Analyze L1/L2/L3 and derive relative phases without inserting defaults."""
    phases = ("L1", "L2", "L3")
    channels = {phase: analyze_channel(registers_by_phase.get(phase), frequency_by_phase.get(phase), sample_rate_hz,
                                       window_consistency_tolerance_deg)
                for phase in phases}
    reference = channels["L1"].get("phase_deg") if channels["L1"].get("valid") else None
    relative = {phase: (wrap_degrees(channels[phase]["phase_deg"] - reference)
                        if reference is not None and channels[phase].get("valid") else None)
                for phase in phases}
    # The stated fs=3.2 kHz and measured 50 Hz imply a 64-sample period.
    # Compare both contiguous 64-sample windows; a large disagreement means
    # that this buffer cannot yet support a defensible fundamental estimate.
    structure_ok = all(channels[p].get("structure_valid") is True for p in phases)
    valid = all(channels[p].get("valid") for p in phases) and structure_ok
    if not valid:
        # A three-phase result is atomic: a partial or cross-cycle set must not
        # leave a visually plausible subset of voltage vectors on the canvas.
        relative = {phase: None for phase in phases}
    return {
        "channels": channels, "relative_angles": relative,
        "absolute_angles": {p: ((channels[p]["phase_deg"] - reference) % 360.0
                                 if valid and reference is not None and channels[p].get("valid") else None)
                            for p in phases},
        "valid": valid, "status": "экспериментальный" if valid else "недостоверный",
        "structure_valid": structure_ok,
        "synchronization_confirmed": bool(synchronization_confirmed),
        "sample_rate_hz": float(sample_rate_hz),
        "reason": "экспериментальный расчёт; точность производителем не подтверждена" if valid
                  else "проверка структуры окна или качества данных не пройдена",
    }
