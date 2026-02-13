# src/lab/data/metadata.py
from __future__ import annotations
from dataclasses import dataclass, asdict
from datetime import datetime
import subprocess

def git_hash() -> str | None:
    try:
        out = subprocess.check_output(["git", "rev-parse", "HEAD"], stderr=subprocess.DEVNULL)
        return out.decode().strip()
    except Exception:
        return None

@dataclass
class RunMeta:
    timestamp: str
    instrument_idn: str
    git_commit: str | None
    notes: str | None = None

def make_run_meta(instrument_idn: str, notes: str | None = None) -> dict:
    m = RunMeta(
        timestamp=datetime.now().isoformat(timespec="seconds"),
        instrument_idn=instrument_idn,
        git_commit=git_hash(),
        notes=notes,
    )
    return asdict(m)
