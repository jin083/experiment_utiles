# src/lab/instruments/base.py
from __future__ import annotations
from dataclasses import dataclass
from lab.transport.visa import VisaTransport

@dataclass
class InstrumentBase:
    io: VisaTransport

    def open(self) -> None:
        self.io.open()

    def close(self) -> None:
        self.io.close()

    def idn(self) -> str:
        return self.io.query("*IDN?")

    def reset(self) -> None:
        self.io.write("*RST")
        self.io.write("*CLS")
