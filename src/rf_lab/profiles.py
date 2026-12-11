"""Versioned instrument instances and role assignments."""
from __future__ import annotations
from dataclasses import dataclass, field
import json
from pathlib import Path


@dataclass(frozen=True)
class InstrumentProfile:
    id: str
    driver: str
    transport: str
    resource: str
    settings: dict = field(default_factory=dict)


def load_profiles(path: str | Path) -> tuple[dict, dict]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("version") != 1:
        raise ValueError("Unsupported profile version")
    instruments = {}
    for item in data["instruments"]:
        p = InstrumentProfile(**item)
        if not all(isinstance(v, str) and v.strip()
                   for v in (p.id, p.driver, p.transport, p.resource)):
            raise ValueError("Invalid instrument identity")
        if p.id in instruments:
            raise ValueError(f"Duplicate instrument ID: {p.id}")
        if p.transport not in ("serial", "tcp", "gpib", "simulated"):
            raise ValueError("Unsupported transport")
        if not isinstance(p.settings, dict):
            raise ValueError("Invalid settings")
        instruments[p.id] = p
    roles = data.get("roles", {})
    if not isinstance(roles, dict):
        raise ValueError("Roles must be an object")
    for role, instance_id in roles.items():
        if instance_id not in instruments:
            raise ValueError(f"Unknown instrument assigned to {role}")
    return instruments, roles


class DriverRegistry:
    """Explicit registration keeps discovery independent of hardware I/O."""
    def __init__(self):
        self._factories = {}

    def register(self, name: str, factory) -> None:
        if name in self._factories:
            raise ValueError(f"Duplicate driver: {name}")
        self._factories[name] = factory

    def create(self, profile: InstrumentProfile, io=None):
        try:
            factory = self._factories[profile.driver]
        except KeyError as exc:
            raise ValueError(f"Unknown driver: {profile.driver}") from exc
        return factory(profile, io)
