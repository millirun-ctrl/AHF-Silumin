"""Validate the observed Sinexcel waveform timebase without fitting frequency."""
from __future__ import annotations

import math
from collections.abc import Sequence

SAMPLE_RATE_HZ = 6400.0
DOCUMENTED_PERIOD_SAMPLES = 128.0
EXPECTED_BUFFER_SAMPLES = 128


def validate_timebase(samples: Sequence[int] | None, frequency_hz: float | None,
                      sample_rate_hz: float = SAMPLE_RATE_HZ,
                      period_tolerance_samples: float = 1.0) -> dict:
    result = {"valid": False, "sample_rate_hz": sample_rate_hz,
              "sample_count": len(samples) if samples is not None else 0,
              "reason": "нет 128 корректных точек"}
    if samples is None or len(samples) != EXPECTED_BUFFER_SAMPLES:
        return result
    try:
        frequency = float(frequency_hz)
        sample_rate = float(sample_rate_hz)
        tolerance = float(period_tolerance_samples)
    except (TypeError, ValueError, OverflowError):
        return {**result, "reason": "частота или параметры временной шкалы некорректны"}
    if (not math.isfinite(frequency) or not math.isfinite(sample_rate) or not math.isfinite(tolerance)
            or frequency <= 0 or sample_rate <= 0 or frequency >= sample_rate / 2 or tolerance < 0):
        return {**result, "reason": "частота или параметры временной шкалы вне допустимых границ"}

    period_samples = sample_rate / frequency
    cycles = len(samples) / period_samples
    period_error = abs(period_samples - DOCUMENTED_PERIOD_SAMPLES)
    points_ok = period_error <= tolerance and abs(cycles - 1.0) <= tolerance / DOCUMENTED_PERIOD_SAMPLES
    valid = points_ok
    reasons = []
    if not points_ok:
        reasons.append("измеренная частота не соответствует одному полному периоду в 128-точечном буфере")
    return {"valid": valid, "sample_rate_hz": sample_rate,
            "sample_interval_us": 1_000_000.0 / sample_rate,
            "sample_count": len(samples), "frequency_hz": frequency,
            "period_samples": period_samples, "period_ms": 1000.0 / frequency,
            "buffer_duration_ms": len(samples) * 1000.0 / sample_rate,
            "expected_cycles": cycles, "period_error_samples": period_error,
            "period_tolerance_samples": tolerance,
            "reason": "; ".join(reasons) if reasons else "в буфере один период; временная структура согласуется"}
