from __future__ import annotations

import math
import struct


def registers_to_bytes(words: list[int]) -> list[int]:
    """Expand Modbus 16-bit words to bytes, high byte first.

    This is a transport-level representation only; it does not define
    histogram point packing, point-to-harmonic mapping, or engineering scale.
    """
    if not words or any(not isinstance(word, int) or not 0 <= word <= 0xFFFF for word in words):
        raise ValueError("Ожидается непустой список UInt16 регистров.")
    result = []
    for word in words:
        result.extend(((word >> 8) & 0xFF, word & 0xFF))
    return result


def decode_float32_be(words: list[int]) -> float:
    if len(words) != 2:
        raise ValueError("Для Float32 требуется ровно два регистра.")
    value = struct.unpack(">f", struct.pack(">HH", *words))[0]
    if not math.isfinite(value):
        raise ValueError("Float32 содержит NaN или бесконечность.")
    return value
