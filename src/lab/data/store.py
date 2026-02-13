# src/lab/data/store.py
from __future__ import annotations

from pathlib import Path
from typing import Any
import json
import time
import numpy as np


def _default_run_id() -> str:
    return time.strftime("%Y%m%d_%H%M%S")


def save_npz(
    *,
    experiment: str,
    name: str,
    payload: dict[str, Any],
    base_dir: str | Path = "data",
    run_id: str | None = None,
) -> Path:
    """
    Save payload to NPZ:
    - numpy arrays: saved directly
    - dict/list/str/int/float: dict/list are JSON-dumped to *_json keys
    """
    base = Path(base_dir)
    out_dir = base / experiment
    out_dir.mkdir(parents=True, exist_ok=True)

    rid = run_id or _default_run_id()
    path = out_dir / f"{name}_{rid}.npz"

    flat: dict[str, Any] = {}
    for k, v in payload.items():
        if isinstance(v, np.ndarray):
            flat[k] = v
        elif isinstance(v, (bytes, bytearray)):
            flat[k] = np.frombuffer(bytes(v), dtype=np.uint8)
        elif isinstance(v, (str, int, float, np.number)):
            flat[k] = v
        elif isinstance(v, (dict, list, tuple)):
            flat[f"{k}_json"] = json.dumps(v)
        else:
            # 마지막 안전장치: repr 저장
            flat[f"{k}_repr"] = repr(v)

    np.savez(path, **flat)
    return path
