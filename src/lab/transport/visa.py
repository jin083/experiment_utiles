# src/lab/transport/visa.py
from __future__ import annotations
from dataclasses import dataclass
import pyvisa


@dataclass
class VisaTransport:
    resource: str
    timeout_ms: int = 5000
    read_termination: str | None = "\n"
    write_termination: str | None = "\n"

    def __post_init__(self) -> None:
        self._rm = pyvisa.ResourceManager()
        self._inst = None

    def open(self) -> None:
        self._inst = self._rm.open_resource(self.resource)
        self._inst.timeout = self.timeout_ms
        if self.read_termination is not None:
            self._inst.read_termination = self.read_termination
        if self.write_termination is not None:
            self._inst.write_termination = self.write_termination

    def close(self) -> None:
        if self._inst is not None:
            self._inst.close()
            self._inst = None

    def write(self, cmd: str) -> None:
        assert self._inst is not None, "Transport not opened"
        self._inst.write(cmd)

    def query(self, cmd: str) -> str:
        assert self._inst is not None, "Transport not opened"
        return str(self._inst.query(cmd)).strip()

    def read_raw(self) -> bytes:
        assert self._inst is not None, "Transport not opened"
        return bytes(self._inst.read_raw())

    def read_bytes(self, n: int) -> bytes:
        """
        Read exactly n bytes from the instrument without stopping on termination.
        Useful for IEEE 488.2 definite-length binary blocks.
        """
        assert self._inst is not None, "Transport not opened"
        return bytes(self._inst.read_bytes(n, break_on_termchar=False))
