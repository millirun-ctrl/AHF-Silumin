"""Frequency-aware least-squares fundamental estimation, independent of UI/Modbus."""
from __future__ import annotations

import math
from collections.abc import Sequence


def wrap_degrees(angle: float) -> float:
    return (float(angle) + 180.0) % 360.0 - 180.0


def fit_fundamental(samples: Sequence[int | float] | None, frequency_hz: float | None,
                    sample_rate_hz: float = 6400.0) -> dict:
    """Fit x[n]=A cos(w n)+B sin(w n)+C with a centered least-squares solve."""
    failed = {"valid": False, "phase_deg": None, "reason": "нет корректных данных"}
    if samples is None or len(samples) != 128:
        return {**failed, "reason": "ожидались 128 Uint8-отсчётов"}
    try:
        values = [float(value) for value in samples]
        frequency = float(frequency_hz)
        sample_rate = float(sample_rate_hz)
    except (TypeError, ValueError, OverflowError):
        return failed
    if (any(not math.isfinite(value) for value in values)
            or not math.isfinite(frequency) or not math.isfinite(sample_rate)
            or frequency <= 0 or sample_rate <= 0 or frequency >= sample_rate / 2):
        return {**failed, "reason": "частота или отсчёты некорректны"}

    omega = 2.0 * math.pi * frequency / sample_rate
    cos_values = [math.cos(omega * index) for index in range(len(values))]
    sin_values = [math.sin(omega * index) for index in range(len(values))]
    mean_x, mean_cos, mean_sin = (sum(values) / len(values),
                                  sum(cos_values) / len(values),
                                  sum(sin_values) / len(values))
    xc = [value - mean_x for value in values]
    cc = [value - mean_cos for value in cos_values]
    ss = [value - mean_sin for value in sin_values]
    c2, s2 = sum(v * v for v in cc), sum(v * v for v in ss)
    cs = sum(c * s for c, s in zip(cc, ss))
    xc_c = sum(x * c for x, c in zip(xc, cc))
    xc_s = sum(x * s for x, s in zip(xc, ss))
    determinant = c2 * s2 - cs * cs
    if not math.isfinite(determinant) or abs(determinant) <= 1e-12:
        return {**failed, "reason": "временное окно вырождено для заданной частоты"}
    a = (xc_c * s2 - xc_s * cs) / determinant
    b = (xc_s * c2 - xc_c * cs) / determinant
    c0 = mean_x - a * mean_cos - b * mean_sin
    fitted = [a * c + b * s + c0 for c, s in zip(cos_values, sin_values)]
    residuals = [value - prediction for value, prediction in zip(values, fitted)]
    residual_rms = math.sqrt(sum(error * error for error in residuals) / len(values))
    centered_rms = math.sqrt(sum(value * value for value in xc) / len(values))
    amplitude = math.hypot(a, b)
    r_squared = max(0.0, 1.0 - sum(error * error for error in residuals)
                    / max(sum(value * value for value in xc), 1e-12))
    snr_db = 20.0 * math.log10(max(amplitude / math.sqrt(2), 1e-12)
                               / max(residual_rms, 1e-12))
    phase = wrap_degrees(math.degrees(math.atan2(-b, a))) if amplitude > 1e-12 else None
    return {"valid": phase is not None, "reason": "модель рассчитана" if phase is not None else "нулевая гармоника",
            "sample_count": len(values), "frequency_hz": frequency, "sample_rate_hz": sample_rate,
            "A": a, "B": b, "C": c0, "amplitude_peak_counts": amplitude,
            "phase_candidate_deg": phase, "phase_deg": phase,
            "residual_rms_counts": residual_rms, "centered_rms_counts": centered_rms,
            "r_squared": r_squared, "snr_db": snr_db,
            "unique_sample_count": len(set(values)),
            "clipped_sample_count": sum(value <= 0 or value >= 255 for value in values),
            "minimum_sample": min(values), "maximum_sample": max(values),
            "fitted_samples": fitted}
