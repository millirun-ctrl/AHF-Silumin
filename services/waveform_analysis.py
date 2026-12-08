"""Decode the byte-array waveform blocks documented by the register map."""
from __future__ import annotations

import math
from collections.abc import Sequence


SAMPLES_PER_PHASE = 128
REGISTERS_PER_PHASE = SAMPLES_PER_PHASE // 2
PHASE_OFFSETS = (0, REGISTERS_PER_PHASE, REGISTERS_PER_PHASE * 2)
WAVEFORM_BLOCKS = {
    "voltage": 0x0500,
    "load_current": 0x05C0,
    "compensation_current": 0x0680,
    "grid_current": 0x0740,
}
PHASE_NAMES = ("L1", "L2", "L3")
OSCILLOSCOPE_CHANNELS = {
    f"{signal}_{phase.lower()}": {
        "signal": signal,
        "phase": phase,
        "address": base + phase_index * 0x40,
        "label": f"{caption} {phase}",
    }
    for signal, (base, caption) in {
        "voltage": (0x0500, "Grid V"),
        "load_current": (0x05C0, "Load I"),
        "compensation_current": (0x0680, "Comp. I"),
        "grid_current": (0x0740, "Grid I"),
    }.items()
    for phase_index, phase in enumerate(PHASE_NAMES)
}


def decode_waveform_block(registers: Sequence[int] | None) -> tuple[list[int], list[int], list[int]] | None:
    """Return L1/L2/L3 raw 8-bit codes in map order (128 points each)."""
    if registers is None or len(registers) < REGISTERS_PER_PHASE * 3:
        return None
    if any(not isinstance(value, int) or not 0 <= value <= 0xFFFF for value in registers[:REGISTERS_PER_PHASE * 3]):
        return None
    phases = []
    for offset in PHASE_OFFSETS:
        samples = [byte for word in registers[offset:offset + REGISTERS_PER_PHASE]
                   for byte in ((word >> 8) & 0xFF, word & 0xFF)]
        phases.append(samples)
    return tuple(phases)  # type: ignore[return-value]


def decode_phase_waveform_block(registers: Sequence[int] | None) -> list[int] | None:
    """Decode one exact 64-register phase block into 128 unsigned samples."""
    if registers is None or len(registers) != REGISTERS_PER_PHASE:
        return None
    if any(not isinstance(value, int) or not 0 <= value <= 0xFFFF for value in registers):
        return None
    return [byte for word in registers for byte in ((word >> 8) & 0xFF, word & 0xFF)]


def sample_statistics(samples: Sequence[int] | None) -> dict[str, float | int] | None:
    """Return raw-byte extrema and AC statistics; no undocumented unit conversion."""
    if not samples:
        return None
    values = [float(sample) for sample in samples]
    mean = sum(values) / len(values)
    centered = [value - mean for value in values]
    rms = math.sqrt(sum(value * value for value in centered) / len(centered))
    return {
        "count": len(values), "min": min(values), "max": max(values),
        "mean": mean, "rms_ac": rms, "peak_ac": max(abs(value) for value in centered),
        "peak_to_peak": max(values) - min(values),
    }


def waveform_capture_span(intervals: dict[str, tuple[float, float] | None]) -> float | None:
    """Elapsed wall-clock span of captured blocks; does not imply simultaneity."""
    if set(intervals) != set(WAVEFORM_BLOCKS):
        return None
    valid = [value for value in intervals.values()
             if value is not None and len(value) == 2 and value[1] >= value[0]]
    if not valid or len(valid) != len(intervals):
        return None
    return max(end for _, end in valid) - min(start for start, _ in valid)
