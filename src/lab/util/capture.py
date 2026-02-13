# src/lab/util/capture.py
from __future__ import annotations

from dataclasses import asdict, is_dataclass
from typing import Any, Mapping

import numpy as np

from lab.instruments.tektronix.mdo4104c import Waveform


def pack_waveforms(
    wfs: Mapping[int, Waveform],
    *,
    prefix: str = "ch",
) -> dict[str, Any]:
    """
    Convert {ch:int -> Waveform(t,y,meta)} to a flat dict suitable for NPZ/HDF5.
    - Arrays become: t_<prefix><ch>, y_<prefix><ch>
    - Meta becomes: meta_<prefix><ch> (plain dict)
    """
    out: dict[str, Any] = {}
    for ch, wf in wfs.items():
        out[f"t_{prefix}{ch}"] = np.asarray(wf.t)
        out[f"y_{prefix}{ch}"] = np.asarray(wf.y)
        out[f"meta_{prefix}{ch}"] = wf.meta
    return out


def pack_settings(**settings: Any) -> dict[str, Any]:
    """
    Store script settings as a dict (JSON-serializable preferred).
    Arrays should be avoided here; keep it simple.
    """
    return {"settings": settings}
