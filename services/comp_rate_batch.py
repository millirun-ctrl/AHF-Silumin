from __future__ import annotations

import math
import struct
from collections.abc import Sequence


def encode_comp_rate_values(values: Sequence[float]) -> list[int]:
    """Encode exactly 49 H2-H50 Float32 values into 98 big-endian registers."""
    if len(values) != 49:
        raise ValueError("Для блока Comp.Rate требуется ровно 49 значений H2–H50.")
    words: list[int] = []
    for index, raw in enumerate(values, start=2):
        value = float(raw)
        if not math.isfinite(value) or not 0.0 <= value <= 110.0:
            raise ValueError(f"H{index}: Comp.Rate должен быть конечным числом 0–110%.")
        words.extend(struct.unpack(">HH", struct.pack(">f", value)))
    return words


def verify_comp_rate_readback(expected: Sequence[float], words: Sequence[int]) -> tuple[list[float], list[tuple[int, float, float]]]:
    """Decode FC03 response and return actual values plus (H, expected, actual) mismatches."""
    if len(expected) != 49 or len(words) != 98:
        raise ValueError("Проверка блока требует 49 значений и ровно 98 регистров.")
    actual_values: list[float] = []
    mismatches: list[tuple[int, float, float]] = []
    for index, target in enumerate(expected):
        actual = struct.unpack(">f", struct.pack(">HH", int(words[index * 2]), int(words[index * 2 + 1])))[0]
        actual_values.append(actual)
        tolerance = max(0.001, abs(float(target)) * 1e-6)
        if not math.isfinite(actual) or abs(actual - float(target)) > tolerance:
            mismatches.append((index + 2, float(target), actual))
    return actual_values, mismatches
