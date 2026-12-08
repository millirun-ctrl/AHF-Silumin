"""Pure decoding helpers for Sinexcel Uint8 waveform register blocks."""
from __future__ import annotations

from collections.abc import Sequence


REGISTERS_PER_CHANNEL = 64
SAMPLES_PER_REGISTER = 2
SAMPLES_PER_CHANNEL = REGISTERS_PER_CHANNEL * SAMPLES_PER_REGISTER


def decode_registers(registers: Sequence[int] | None) -> list[int] | None:
    """Decode exactly 64 Modbus words as 128 Uint8 points, high byte first."""
    if registers is None or len(registers) != REGISTERS_PER_CHANNEL:
        return None
    if any(not isinstance(word, int) or isinstance(word, bool) or not 0 <= word <= 0xFFFF
           for word in registers):
        return None
    return [point for word in registers for point in ((word >> 8) & 0xFF, word & 0xFF)]
