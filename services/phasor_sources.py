"""Read-only mapping of CT Location to a consistent phasor measurement point."""
from __future__ import annotations

import math
import struct
from collections.abc import Sequence


GRID_CONFIG = {
    "label": "Grid",
    "current": (0x0028, 0x002A, 0x002C),
    "thdi": (0x002E, 0x0030, 0x0032),
    "active": (0x001E, 0x0020, 0x0022),
    "reactive": (0x0040, 0x0042, 0x0044),
    "apparent": (0x0018, 0x001A, 0x001C),
    "pf": (0x0034, 0x0036, 0x0038),
    "cosphi": (0x0046, 0x0048, 0x004A),
    "current_waveform": 0x0740,
}
LOAD_CONFIG = {
    "label": "Load",
    "current": (0x0000, 0x0002, 0x0004),
    "thdi": (0x0006, 0x0008, 0x000A),
    "active": (0x006A, 0x006C, 0x006E),
    "reactive": (0x004C, 0x004E, 0x0050),
    "apparent": (0x0064, 0x0066, 0x0068),
    "pf": (0x000C, 0x000E, 0x0010),
    "cosphi": (0x0070, 0x0072, 0x0074),
    "current_waveform": 0x05C0,
}
VOLTAGE_WAVEFORM_ADDRESS = 0x0500
VOLTAGE_PHASE_WAVEFORM_ADDRESSES = (0x0500, 0x0540, 0x0580)
LOAD_CURRENT_PHASE_WAVEFORM_ADDRESSES = (0x05C0, 0x0600, 0x0640)
COMPENSATION_CURRENT_PHASE_WAVEFORM_ADDRESSES = (0x0680, 0x06C0, 0x0700)
GRID_CURRENT_PHASE_WAVEFORM_ADDRESSES = (0x0740, 0x0780, 0x07C0)
VOLTAGE_RMS_REGISTERS = (0x0076, 0x0078, 0x007A)
GRID_FREQUENCY_REGISTERS = (0x007C, 0x007E, 0x0080)
LOAD_CURRENT_RMS_REGISTERS = (0x0000, 0x0002, 0x0004)
COMPENSATION_CURRENT_RMS_REGISTERS = (0x0052, 0x0054, 0x0056)
GRID_CURRENT_RMS_REGISTERS = (0x0028, 0x002A, 0x002C)
VOLTAGE_THD_REGISTERS = (0x0082, 0x0084, 0x0086)
REQUIRED_PHASOR_INTERVALS = (
    "analog", "grid_voltage_rms", "grid_voltage_thd", "ct_location",
    "grid_voltage_waveform", "current_waveform",
)


def decode_ct_location(registers: Sequence[int] | None) -> str | None:
    """Decode fresh Float32 setting: 0=Grid, 1=Load; unknown never defaults."""
    if registers is None or len(registers) < 2:
        return None
    try:
        value = struct.unpack(">f", struct.pack(">HH", int(registers[0]), int(registers[1])))[0]
    except (ValueError, TypeError, OverflowError, struct.error):
        return None
    if not math.isfinite(value):
        return None
    if abs(value) < 0.01:
        return "grid"
    if abs(value - 1.0) < 0.01:
        return "load"
    return None


def phasor_config(ct_side: str | None) -> dict | None:
    if ct_side == "grid":
        return GRID_CONFIG
    if ct_side == "load":
        return LOAD_CONFIG
    return None


def current_waveform_address(ct_side: str | None) -> int | None:
    config = phasor_config(ct_side)
    return config["current_waveform"] if config else None


def phasor_measurement_span(intervals: dict) -> float | None:
    """Return total wall-clock span of required blocks; None if any mark is missing."""
    spans = [intervals.get(name) for name in REQUIRED_PHASOR_INTERVALS]
    if any(not span or len(span) != 2 or span[0] is None or span[1] is None for span in spans):
        return None
    starts = [float(span[0]) for span in spans]
    ends = [float(span[1]) for span in spans]
    if any(end < start for start, end in zip(starts, ends)):
        return None
    return max(ends) - min(starts)
