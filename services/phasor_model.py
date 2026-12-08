"""Typed immutable results passed from Phasor Engine to the display layer."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class ChannelMeasurement:
    key: str
    signal: str
    phase: str
    register_address: int
    raw_registers: tuple[int, ...] = ()
    samples: tuple[int, ...] = ()
    rms: float | None = None
    frequency_hz: float | None = None
    read_metadata: dict[str, Any] = field(default_factory=dict)
    frequency_read_at: tuple[float | None, float | None] = (None, None)
    timebase: dict[str, Any] = field(default_factory=dict)
    fit: dict[str, Any] = field(default_factory=dict)
    quality: dict[str, Any] = field(default_factory=dict)
    phase_absolute_deg: float | None = None
    phase_relative_deg: float | None = None
    angle_status: str = "недостоверный"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PhasorGroup:
    name: str
    channels: dict[str, ChannelMeasurement]
    relative_angles_deg: dict[str, float | None]
    interphase_angles_deg: dict[str, float | None]
    synchronized: bool
    status: str
    reason: str
    stable_between_cycles: bool | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name,
                "channels": {phase: channel.to_dict() for phase, channel in self.channels.items()},
                "relative_angles_deg": dict(self.relative_angles_deg),
                "interphase_angles_deg": dict(self.interphase_angles_deg),
                "synchronized": self.synchronized, "status": self.status,
                "reason": self.reason, "stable_between_cycles": self.stable_between_cycles}


@dataclass(frozen=True)
class PhasorSnapshot:
    cycle: int | str | None
    device_ip: str | None
    measured_at: float | None
    sample_rate_hz: float
    ct_location: str | None
    ct_location_registers: tuple[int, ...]
    ct_location_read_at: tuple[float | None, float | None]
    frequencies_hz: dict[str, float | None]
    frequency_read_at: tuple[float | None, float | None]
    voltage: PhasorGroup
    current: PhasorGroup
    compensation: PhasorGroup
    i_over_u_status: str
    read_diagnostics: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"cycle": self.cycle, "device_ip": self.device_ip,
                "measured_at": self.measured_at, "sample_rate_hz": self.sample_rate_hz,
                "ct_location": self.ct_location,
                "ct_location_registers": list(self.ct_location_registers),
                "ct_location_read_at": list(self.ct_location_read_at),
                "frequencies_hz": dict(self.frequencies_hz),
                "frequency_read_at": list(self.frequency_read_at),
                "voltage": self.voltage.to_dict(), "current": self.current.to_dict(),
                "compensation": self.compensation.to_dict(),
                "i_over_u_status": self.i_over_u_status,
                "read_diagnostics": self.read_diagnostics}
