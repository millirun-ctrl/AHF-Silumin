"""Confirmed register addressing and codecs for the filter settings page."""
from __future__ import annotations

import math
import struct


HARMONICS = tuple(range(2, 51))
MODES = ("mode1", "mode2", "mode3")
MODE_OFFSETS = {"mode1": 0x0000, "mode2": 0x0006, "mode3": 0x000C}


def phase_angle_register(harmonic: int) -> int:
    """Return the documented Phase_Offsets register used by V15.61."""
    h = int(harmonic)
    if 3 <= h <= 13 and h % 2:
        return 0x2502 + (h - 3)
    if 2 <= h <= 14 and h % 2 == 0:
        return 0x2514 + (h - 2)
    if 15 <= h <= 49 and h % 2:
        return 0x2522 + (h - 15) * 2
    if 16 <= h <= 50 and h % 2 == 0:
        return 0x2524 + (h - 16) * 2
    raise ValueError(f"Для H{h} нет адреса Phase Angle в карте регистров.")


def mode_register(harmonic: int, mode: str) -> tuple[int, int]:
    """Return MODE register address and bit index for an unsigned 32-bit mask."""
    h = int(harmonic)
    mode_key = str(mode).lower()
    if mode_key not in MODE_OFFSETS:
        raise ValueError(f"Неизвестный режим: {mode!r}")
    if 2 <= h <= 24:
        base, bit = 0x3200, h - 2
    elif 25 <= h <= 47:
        base, bit = 0x3202, h - 25
    elif 48 <= h <= 61:
        base, bit = 0x3204, h - 48
    else:
        raise ValueError(f"H{h} вне диапазона регистров MODE.")
    return base + MODE_OFFSETS[mode_key], bit


def decode_mode_mask(words: list[int] | tuple[int, ...]) -> int:
    """Decode the numeric integer-valued Float32 MODE mask, high word first."""
    if len(words) != 2:
        raise ValueError("Для маски MODE требуется ровно два регистра.")
    high, low = int(words[0]), int(words[1])
    if not (0 <= high <= 0xFFFF and 0 <= low <= 0xFFFF):
        raise ValueError("Слова MODE должны быть в диапазоне 0…65535.")
    value = struct.unpack(">f", struct.pack(">HH", high, low))[0]
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"Некорректная Float32 маска MODE: {value!r}.")
    rounded = round(value)
    if abs(value - rounded) > 0.001:
        raise ValueError(f"Маска MODE должна быть целым Float32, получено {value!r}.")
    mask = int(rounded)
    if mask > 0x7FFFFF:
        raise ValueError(f"Маска MODE {mask} выходит за диапазон 23 бит.")
    return mask


def encode_mode_mask(mask: int) -> list[int]:
    """Encode an integer-valued MODE mask as IEEE-754 Float32, high word first."""
    value = int(mask)
    if not 0 <= value <= 0x7FFFFF:
        raise ValueError("Маска MODE должна быть целым значением в диапазоне 0…0x7FFFFF.")
    return list(struct.unpack(">HH", struct.pack(">f", float(value))))


def encode_float32(value: float) -> list[int]:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("Значение должно быть конечным числом.")
    return list(struct.unpack(">HH", struct.pack(">f", number)))


def decode_spectrum_byte(words: list[int] | tuple[int, ...], point_index: int) -> int:
    """Decode packed spectrum points using the V15.61 high-byte-first map."""
    index = int(point_index)
    if index < 0 or index >= len(words) * 2:
        raise IndexError("Индекс отсчёта спектра вне прочитанного блока.")
    word = int(words[index // 2])
    return (word >> 8) & 0xFF if index % 2 == 0 else word & 0xFF


def select_harmonics(scope: str) -> list[int]:
    """Select harmonics by visible parity filter."""
    if scope == "Чётные":
        return [h for h in HARMONICS if h % 2 == 0]
    if scope == "Нечётные":
        return [h for h in HARMONICS if h % 2]
    return list(HARMONICS)


def ct_mode_allowed(mode, ct_value):
    if mode == "mode3":
        return True
    if ct_value is None or not math.isfinite(ct_value):
        return False
    return (mode == "mode1" and abs(ct_value - 1) < .01) or (mode == "mode2" and abs(ct_value) < .01)
