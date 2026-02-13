# src/lab/instruments/tektronix/mdo4104c.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Literal

import numpy as np

from lab.instruments.base import InstrumentBase


@dataclass
class Waveform:
    t: np.ndarray
    y: np.ndarray
    meta: dict


class MDO4104C(InstrumentBase):
    # -------------------------
    # Low-level helpers
    # -------------------------
    def _err(self) -> str:
        """Return one error from the instrument error queue."""
        try:
            return self.io.query("SYST:ERR?").strip()
        except Exception:
            return "SYST:ERR? failed"

    def _write_checked(self, cmd: str) -> None:
        """Write and optionally check error. Keep lightweight."""
        self.io.write(cmd)

    def _read_exact(self, n: int) -> bytes:
        """
        Read exactly n bytes.
        Prefer a transport-level read_bytes(n) when available.
        """
        if hasattr(self.io, "read_bytes"):
            return self.io.read_bytes(n)  # type: ignore[attr-defined]

        chunks: list[bytes] = []
        got = 0
        while got < n:
            b = self.io.read_raw()
            if not b:
                raise TimeoutError(f"read_raw returned empty while needing {n} bytes")
            chunks.append(b)
            got += len(b)
        data = b"".join(chunks)
        if len(data) > n:
            # Keep extra bytes for next read is not possible with current transport.
            # So we fail loudly to avoid silent corruption.
            raise ValueError(
                f"read_exact got {len(data)} bytes but expected {n}. "
                f"Transport needs buffered reads."
            )
        return data

    def _read_definite_length_block(self) -> bytes:
        """
        Robust IEEE 488.2 definite-length block reader:
        - header: b'#' + <ndigits> + <nbytes ascii> + <data>
        """
        head = self._read_exact(2)  # b'#' + ndigits
        if not head.startswith(b"#"):
            raise ValueError(f"Not a definite-length block: head={head!r}")
        nd = int(head[1:2].decode())

        len_ascii = self._read_exact(nd)
        nbytes = int(len_ascii.decode())

        data = self._read_exact(nbytes)
        return data

    # -------------------------
    # Basic run control
    # -------------------------
    def stop(self) -> None:
        self._write_checked("ACQ:STATE STOP")

    def run(self) -> None:
        self._write_checked("ACQ:STATE RUN")

    # -------------------------
    # Configuration: channels / trigger / timebase
    # -------------------------
    def set_channel(
        self,
        ch: int,
        on: bool = True,
        scale_v_per_div: float | None = None,
        offset_v: float | None = None,
        coupling: Literal["DC", "AC", "DCREJ"] | None = None,
        termination_ohm: int | None = None,  # 50 or 1_000_000
        bandwidth_limit_hz: float | None = None,  # optional, if supported
    ) -> None:
        self._write_checked(f"SEL:CH{ch} {'ON' if on else 'OFF'}")
        if scale_v_per_div is not None:
            self._write_checked(f"CH{ch}:SCA {scale_v_per_div}")
        if offset_v is not None:
            self._write_checked(f"CH{ch}:OFFS {offset_v}")
        if coupling is not None:
            self._write_checked(f"CH{ch}:COUP {coupling}")
        if termination_ohm is not None:
            if termination_ohm == 50:
                self._write_checked(f"CH{ch}:TER 50")
            else:
                self._write_checked(f"CH{ch}:TER MEG")
        if bandwidth_limit_hz is not None:
            # Some Tek models support CHx:BANdwidth <Hz> or CHx:BANdwidth LIMit
            # Keep optional; safe to comment out if unsupported.
            self._write_checked(f"CH{ch}:BAN {bandwidth_limit_hz}")

    def set_trigger_edge(
        self,
        source: str = "CH1",
        level_v: float = 1.0,
        slope: Literal["RISE", "FALL", "EITH"] = "RISE",
        mode: Literal["AUTO", "NORM"] | None = "NORM",
    ) -> None:
        self._write_checked("TRIG:A:TYP EDGE")
        self._write_checked(f"TRIG:A:EDGE:SOU {source}")
        self._write_checked(f"TRIG:A:EDGE:SLO {slope}")
        src = source.upper()
        if src.startswith("CH"):
            self._write_checked(f"TRIG:A:LEV:{src} {level_v}")
        elif src.startswith("D"):
            self._write_checked(f"TRIG:A:LEV:{src} {level_v}")
        elif src == "AUX":
            self._write_checked(f"TRIG:A:LEV:AUXIN {level_v}")
        else:
            raise ValueError(
                "Unsupported edge trigger source for trigger level; use CH1-CH4, D0-D15, or AUX"
            )
        if mode is not None:
            self._write_checked(f"TRIG:A:MOD {mode}")

    def set_trigger_holdoff_time(self, seconds: float) -> None:
        """
        Set trigger A holdoff time in seconds.

        Wraps TRIGger:A:HOLDoff:TIMe.
        See Tektronix MDO4000 programmer manual for valid ranges.
        """
        self._write_checked(f"TRIG:A:HOLD:TIM {seconds}")

    def set_trigger_edge_coupling(
        self,
        coupling: Literal["DC", "AC", "HFREJ", "LFREJ", "NOISEREJ"],
    ) -> None:
        """
        Set trigger A edge coupling.

        Allowed values (see programmer manual):
        - \"DC\"
        - \"AC\"
        - \"HFREJ\"  (high-frequency reject)
        - \"LFREJ\"  (low-frequency reject)
        - \"NOISEREJ\"
        """
        self._write_checked(f"TRIG:A:EDGE:COUP {coupling}")

    def set_trigger_pulse_width(
        self,
        source: str = "CH1",
        width_s: float = 1e-6,
        when: Literal["LESS", "MORE", "EQUAL", "UNEQUAL"] = "MORE",
        mode: Literal["AUTO", "NORM"] | None = "NORM",
    ) -> None:
        """
        Configure A trigger as pulse width trigger with a single width threshold.

        - when=LESS    -> LESSThan
        - when=MORE    -> MOREthan
        - when=EQUAL   -> EQual
        - when=UNEQUAL -> UNEQual
        """
        when_map = {
            "LESS": "LESSTHAN",
            "MORE": "MORETHAN",
            "EQUAL": "EQUAL",
            "UNEQUAL": "UNEQUAL",
        }
        self._write_checked("TRIG:A:TYP PULS")
        self._write_checked("TRIG:A:PULS:CLA WID")
        self._write_checked(f"TRIG:A:PULS:WID:SOU {source}")
        self._write_checked(f"TRIG:A:PULS:WID:WID {width_s}")
        self._write_checked(f"TRIG:A:PULS:WID:WHE {when_map[when]}")
        if mode is not None:
            self._write_checked(f"TRIG:A:MOD {mode}")

    def set_timebase(
        self,
        sec_per_div: float | None = None,
        record_length: int | None = None,
        position_percent: float | None = None,
        position_s: float | None = None,  # deprecated alias for position_percent
    ) -> None:
        if sec_per_div is not None:
            self._write_checked(f"HOR:SCA {sec_per_div}")
        if record_length is not None:
            self._write_checked(f"HOR:RECO {record_length}")
        if position_percent is not None and position_s is not None:
            raise ValueError("Use either position_percent or position_s, not both")
        if position_percent is None:
            position_percent = position_s
        if position_percent is not None:
            self._write_checked(f"HOR:POS {position_percent}")

    def set_acq_mode(self, mode: Literal["SAMP", "PEAK", "HIR", "AVE"] = "SAMP") -> None:
        """
        Acquisition mode:
        - SAMP (sample)
        - PEAK (peak detect)
        - HIR (hi-res)
        - AVE (average) -> requires averaging count config separately
        """
        self._write_checked(f"ACQ:MOD {mode}")

    # -------------------------
    # Acquisition: single
    # -------------------------
    def acquire_single(self, timeout_s: float = 5.0) -> None:
        """
        Arm single acquisition and wait until it completes.
        Use both TRIG:STATE? and ACQ:STATE? for robustness.
        """
        import time

        self._write_checked("*CLS")
        self._write_checked("ACQ:STOPA SEQ")
        self._write_checked("ACQ:STATE STOP")
        self._write_checked("ACQ:STATE RUN")

        t0 = time.time()
        last_trig_state = ""
        while True:
            # TRIG:STATE? usually returns READY/ARMED/TRIGGER/SAVE/STOP etc (model-dependent).
            # ACQ:STATE? returns 0/1 or STOP/RUN.
            try:
                acq = self.io.query("ACQ:STATE?").strip()
            except Exception:
                acq = ""

            try:
                last_trig_state = self.io.query("TRIG:STATE?").strip()
            except Exception:
                last_trig_state = ""

            # Common "done" patterns:
            if acq in ("0", "STOP"):
                return

            if time.time() - t0 > timeout_s:
                raise TimeoutError(
                    f"Acquire timeout; acq_state={acq!r}, trig_state={last_trig_state!r}, last_err={self._err()}"
                )
            time.sleep(0.02)

    def acquire_single_opc(self, timeout_s: float = 5.0) -> None:
        """
        Backwards-compatible alias for acquire_single().

        Some scripts expect an *_opc variant; this keeps that API while using
        the polling-based implementation above.
        """
        self.acquire_single(timeout_s=timeout_s)

    # -------------------------
    # Waveform transfer
    # -------------------------
    def _waveform_preamble(self) -> dict:
        """Snapshot WFMPRE (preamble) for current DATA:SOURCE."""
        xincr = float(self.io.query("WFMOUTPRE:XINCR?"))
        xzero = float(self.io.query("WFMOUTPRE:XZERO?"))
        ymult = float(self.io.query("WFMOUTPRE:YMULT?"))
        yzero = float(self.io.query("WFMOUTPRE:YZERO?"))
        yoff = float(self.io.query("WFMOUTPRE:YOFF?"))
        npts = int(float(self.io.query("WFMOUTPRE:NR_PT?")))
        return {
            "xincr": xincr,
            "xzero": xzero,
            "ymult": ymult,
            "yzero": yzero,
            "yoff": yoff,
            "npts_reported": npts,
        }

    def fetch_waveform(
        self,
        ch: int = 1,
        *,
        width: int = 1,  # 1 or 2 bytes per sample
        encoding: Literal["RIBINARY", "RPBINARY"] = "RIBINARY",
        start: int | None = None,
        stop: int | None = None,
    ) -> Waveform:
        """
        Fetch waveform from a channel.
        - width=1: int8
        - width=2: int16
        NOTE: Tek encoding names:
          - RIBINARY: signed integer
          - RPBINARY: unsigned? (device dependent). Use RIBINARY by default.
        """
        self._write_checked(f"DATA:SOURCE CH{ch}")
        self._write_checked(f"DATA:ENCDG {encoding}")
        self._write_checked(f"DATA:WIDTH {width}")

        # Use explicit data window: default to full record
        if start is not None:
            self._write_checked(f"DATA:START {start}")
        else:
            self._write_checked("DATA:START 1")

        if stop is not None:
            self._write_checked(f"DATA:STOP {stop}")
        else:
            # Use record length from preamble for safety
            pre = self._waveform_preamble()
            self._write_checked(f"DATA:STOP {pre['npts_reported']}")

        pre = self._waveform_preamble()

        # Request binary block
        self._write_checked("CURVE?")
        data = self._read_definite_length_block()

        if width == 1:
            raw = np.frombuffer(data, dtype=np.int8)
        elif width == 2:
            # Tek often uses big-endian for binary; your original code assumed big-endian.
            raw = np.frombuffer(data, dtype=">i2")
        else:
            raise ValueError("width must be 1 or 2")

        # Trim to reported points if needed
        n = min(raw.size, int(pre["npts_reported"]))
        raw = raw[:n]

        # Scale
        y = (raw.astype(np.float64) - pre["yoff"]) * pre["ymult"] + pre["yzero"]
        t = pre["xzero"] + np.arange(n, dtype=np.float64) * pre["xincr"]

        meta = {"ch": ch, **pre, "data_width": width, "data_enc": encoding}
        return Waveform(t=t, y=y, meta=meta)

    def measure_delay_immediate(
        self,
        source_from: str,
        source_to: str,
        edge_from: Literal["RISE", "FALL"] = "RISE",
        edge_to: Literal["RISE", "FALL"] = "RISE",
        direction: Literal["FORW", "BACKW"] = "FORW",
    ) -> float:
        """
        Return immediate delay measurement in seconds between two sources.
        """
        direction_map = {"FORW": "FORWARDS", "BACKW": "BACKWARDS"}
        self._write_checked("MEAS:IMMED:TYP DEL")
        self._write_checked(f"MEAS:IMMED:SOU1 {source_from}")
        self._write_checked(f"MEAS:IMMED:SOU2 {source_to}")
        self._write_checked(f"MEAS:IMMED:DEL:EDGE1 {edge_from}")
        self._write_checked(f"MEAS:IMMED:DEL:EDGE2 {edge_to}")
        self._write_checked(f"MEAS:IMMED:DEL:DIR {direction_map[direction]}")
        return float(self.io.query("MEAS:IMMED:VAL?"))

    def fetch_waveforms(
        self,
        channels: Iterable[int],
        *,
        width: int = 1,
        encoding: Literal["RIBINARY", "RPBINARY"] = "RIBINARY",
    ) -> dict[int, Waveform]:
        """
        Fetch multiple channels sequentially.
        Important: all waveforms should share xincr/xzero if they were acquired together.
        We'll verify and store a warning in meta if mismatch is found.
        """
        out: dict[int, Waveform] = {}
        refs: dict[str, float] | None = None

        for ch in channels:
            wf = self.fetch_waveform(ch=ch, width=width, encoding=encoding)
            out[ch] = wf
            if refs is None:
                refs = {"xincr": wf.meta["xincr"], "xzero": wf.meta["xzero"], "npts": wf.meta["npts_reported"]}
            else:
                if abs(wf.meta["xincr"] - refs["xincr"]) > 0:
                    wf.meta["warning"] = "xincr mismatch across channels"
                if abs(wf.meta["xzero"] - refs["xzero"]) > 0:
                    wf.meta["warning"] = "xzero mismatch across channels"
        return out
