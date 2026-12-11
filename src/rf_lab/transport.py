"""Bounded, local byte transports. One owner per physical connection."""
from __future__ import annotations
import socket
import threading
import time
from contextlib import contextmanager
from typing import Protocol


class ByteTransport(Protocol):
    def write(self, data: bytes) -> None: ...
    def read(self, count: int, timeout: float) -> bytes: ...
    def close(self) -> None: ...


class SerialTransport:
    def __init__(self, port: str, baud: int = 115200, timeout: float = 3.0):
        import serial
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        self._serial = serial.Serial(port, baud, timeout=timeout,
                                     write_timeout=timeout)

    def write(self, data: bytes) -> None:
        if self._serial.write(data) != len(data):
            raise OSError("Short serial write")

    def read(self, count: int, timeout: float) -> bytes:
        self._serial.timeout = timeout
        return self._serial.read(count)

    def close(self) -> None:
        self._serial.close()


class TcpTransport:
    def __init__(self, host: str, port: int, timeout: float = 3.0):
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        self._socket = socket.create_connection((host, port), timeout)
        self._write_timeout = timeout

    def write(self, data: bytes) -> None:
        self._socket.settimeout(self._write_timeout)
        self._socket.sendall(data)

    def read(self, count: int, timeout: float) -> bytes:
        self._socket.settimeout(timeout)
        try:
            data = self._socket.recv(count)
        except socket.timeout:
            return b""
        if not data:
            raise ConnectionError("TCP peer disconnected")
        return data

    def close(self) -> None:
        self._socket.close()


class Session:
    """Serialize operations and refuse reuse after ambiguous I/O failure."""
    def __init__(self, transport: ByteTransport):
        self.transport = transport
        self._lock = threading.RLock()
        self._failed = False
        self._closed = False

    @contextmanager
    def transaction(self):
        with self._lock:
            if self._failed or self._closed:
                raise RuntimeError("Session unusable; close and reconnect")
            try:
                yield
            except (OSError, TimeoutError):
                self._failed = True
                raise

    def write(self, data: bytes) -> None:
        self.transport.write(data)

    def read_until(self, marker: bytes, timeout: float,
                   max_bytes: int = 65536) -> bytes:
        if not marker or timeout <= 0 or max_bytes < len(marker):
            raise ValueError("Invalid read parameters")
        deadline = time.monotonic() + timeout
        data = bytearray()
        while len(data) < max_bytes:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            chunk = self.transport.read(1, remaining)
            if not chunk:
                break
            data.extend(chunk)
            if data.endswith(marker):
                return bytes(data[:-len(marker)])
        raise TimeoutError("Incomplete or oversized response; reconnect required")

    def close(self) -> None:
        with self._lock:
            if not self._closed:
                self._closed = True
                self.transport.close()


class TextInstrument:
    """Line-oriented direct serial or TCP instrument."""
    def __init__(self, session: Session, tx_end: bytes = b"\r\n",
                 rx_end: bytes = b"\n", timeout: float = 5.0):
        if not rx_end or timeout <= 0:
            raise ValueError("Invalid response framing")
        self.session = session
        self.tx_end = tx_end
        self.rx_end = rx_end
        self.timeout = timeout

    def write(self, command: bytes) -> None:
        with self.session.transaction():
            self.session.write(command + self.tx_end)

    def query(self, command: bytes) -> bytes:
        with self.session.transaction():
            self.session.write(command + self.tx_end)
            return self.session.read_until(self.rx_end, self.timeout)
