"""Prologix GPIB-USB ASCII command transport.

One adapter object per physical port. Address, settings, command and response
are atomic across all instrument instances sharing this adapter.
"""
from __future__ import annotations
from dataclasses import dataclass
from .transport import Session


@dataclass(frozen=True)
class GpibSettings:
    address: int
    eos: int = 0  # 0 CRLF, 1 CR, 2 LF, 3 none
    eoi: bool = True
    read_timeout_ms: int = 3000
    response_timeout_s: float = 5.0
    read_mode: str = "eoi"  # alternatively "lf" or "cr"

    def __post_init__(self):
        if not 0 <= self.address <= 30:
            raise ValueError("GPIB address must be 0..30")
        if self.eos not in (0, 1, 2, 3):
            raise ValueError("Invalid GPIB EOS")
        if not 1 <= self.read_timeout_ms <= 3000:
            raise ValueError("Adapter timeout must be 1..3000 ms")
        if self.response_timeout_s <= self.read_timeout_ms / 1000:
            raise ValueError("Host timeout must exceed adapter timeout")
        if self.read_mode not in ("eoi", "lf", "cr"):
            raise ValueError("Unsupported read mode")


class PrologixAdapter:
    def __init__(self, session: Session):
        self.session = session
        self._initialized = False

    def _control(self, command: str) -> None:
        self.session.write(command.encode("ascii") + b"\n")

    def _prepare(self, settings: GpibSettings) -> None:
        if not self._initialized:
            # Do not issue IFC, device clear or reset automatically.
            self._control("++savecfg 0")
            self._control("++mode 1")
            self._control("++auto 0")
            self._initialized = True
        self._control(f"++addr {settings.address}")
        self._control(f"++eos {settings.eos}")
        self._control(f"++eoi {int(settings.eoi)}")
        self._control(f"++read_tmo_ms {settings.read_timeout_ms}")
        self._control("++eot_char 4")
        self._control(f"++eot_enable {int(settings.read_mode == 'eoi')}")

    @staticmethod
    def _payload(command: bytes) -> bytes:
        # M1 supports ASCII commands only. Escape '+' to prevent controller
        # command interpretation. EOS is supplied by the adapter.
        if not command or any(b < 32 or b > 126 for b in command):
            raise ValueError("Expected printable ASCII without terminators")
        return command.replace(b"+", b"\x1b+") + b"\n"

    def write(self, settings: GpibSettings, command: bytes) -> None:
        payload = self._payload(command)
        with self.session.transaction():
            self._prepare(settings)
            self.session.write(payload)

    def query(self, settings: GpibSettings, command: bytes) -> bytes:
        payload = self._payload(command)
        with self.session.transaction():
            self._prepare(settings)
            self.session.write(payload)
            mode = settings.read_mode
            if mode == "eoi":
                self._control("++read eoi")
                marker = b"\x04"
            else:
                self._control("++read " + ("10" if mode == "lf" else "13"))
                marker = b"\n" if mode == "lf" else b"\r"
            return self.session.read_until(marker, settings.response_timeout_s)

    def close(self) -> None:
        self.session.close()


class GpibInstrument:
    def __init__(self, adapter: PrologixAdapter, settings: GpibSettings):
        self.adapter = adapter
        self.settings = settings

    def write(self, command: bytes) -> None:
        self.adapter.write(self.settings, command)

    def query(self, command: bytes) -> bytes:
        return self.adapter.query(self.settings, command)
