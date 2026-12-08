"""Configurable acceptance criteria for experimental waveform estimates."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class QualityThresholds:
    min_amplitude_counts: float = 1.0
    min_snr_db: float = 2.0
    min_r_squared: float = 0.25
    period_tolerance_samples: float = 1.0
    min_unique_samples: int = 8


def assess_quality(fit: dict, timebase: dict, thresholds: QualityThresholds) -> dict:
    reasons = []
    if not fit.get("valid"):
        reasons.append(str(fit.get("reason", "аппроксимация не выполнена")))
    if fit.get("amplitude_peak_counts", 0.0) < thresholds.min_amplitude_counts:
        reasons.append(f"основная гармоника ниже {thresholds.min_amplitude_counts:g} кодов")
    if fit.get("snr_db", float("-inf")) < thresholds.min_snr_db:
        reasons.append(f"SNR ниже {thresholds.min_snr_db:g} дБ")
    if fit.get("r_squared", 0.0) < thresholds.min_r_squared:
        reasons.append(f"R² ниже {thresholds.min_r_squared:.2f}")
    if fit.get("unique_sample_count", 0) < thresholds.min_unique_samples:
        reasons.append("недостаточно уникальных отсчётов")
    if fit.get("clipped_sample_count", 0):
        reasons.append("есть клиппинг Uint8 на границе 0/255")
    if not timebase.get("valid"):
        reasons.append(str(timebase.get("reason", "временная структура не подтверждена")))
    valid = not reasons
    return {"valid": valid, "status": "предварительный" if valid else "недостоверный",
            "reason": "качество проходит настраиваемые критерии; оценка waveform экспериментальная"
            if valid else "; ".join(dict.fromkeys(reasons))}
