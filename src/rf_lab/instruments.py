"""Capability contracts and simulated NF receiver."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Protocol
import math


class CommandIO(Protocol):
    def write(self, command: bytes) -> None: ...
    def query(self, command: bytes) -> bytes: ...


@dataclass(frozen=True)
class NoiseReading:
    frequency_hz: float
    nf_db: float
    gain_db: float
    timestamp: str
    raw: bytes
    simulated: bool = False


class NoiseReceiver(Protocol):
    def configure(self, frequency_hz: float) -> None: ...
    def calibrate(self) -> None: ...
    def measure(self) -> NoiseReading: ...


class SignalGenerator(Protocol):
    def set_frequency(self, frequency_hz: float) -> None: ...
    def set_power(self, power_dbm: float) -> None: ...
    def rf_enable(self, enabled: bool) -> None: ...


class SimulatedNoiseReceiver:
    """Deterministic mock, not an RF/noise accuracy model."""
    def __init__(self, nf_db: float = 0.8, gain_db: float = 20.0):
        self.nf_db = nf_db
        self.gain_db = gain_db
        self.frequency_hz = None
        self._calibrated = False

    def configure(self, frequency_hz: float) -> None:
        if not math.isfinite(frequency_hz) or frequency_hz <= 0:
            raise ValueError("Invalid frequency")
        if frequency_hz != self.frequency_hz:
            self._calibrated = False
        self.frequency_hz = frequency_hz

    def calibrate(self) -> None:
        if self.frequency_hz is None:
            raise RuntimeError("Configure before calibration")
        self._calibrated = True

    def measure(self) -> NoiseReading:
        if not self._calibrated:
            raise RuntimeError("Receiver not calibrated")
        return NoiseReading(self.frequency_hz, self.nf_db, self.gain_db,
                            datetime.now(timezone.utc).isoformat(),
                            f"{self.nf_db},{self.gain_db}".encode("ascii"),
                            simulated=True)
