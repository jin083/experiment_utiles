# experiment/aom_delay/meas_aom_delay.py
from __future__ import annotations

from lab.instruments.tektronix.mdo4104c import MDO4104C
from lab.transport.visa import VisaTransport

from lab.util.capture import pack_waveforms, pack_settings
from lab.data.store import save_npz


def main() -> None:
    # ---- Connection (IP) ----
    ip = "192.168.0.10"  # TODO
    resource = f"TCPIP0::{ip}::INSTR"  # Tek VXI-11
    io = VisaTransport(resource, timeout_ms=20000)
    scope = MDO4104C(io)

    # ---- What to capture ----
    channels = [1, 2, 3]  # CH1=TTL, CH2=RF/VCO monitor, CH3=PD

    # ---- Scope settings (raw capture only) ----
    ch_cfg = {
        1: dict(on=True, scale_v_per_div=1.0, termination_ohm=1_000_000),
        2: dict(on=True, scale_v_per_div=0.2, termination_ohm=50),
        3: dict(on=True, scale_v_per_div=0.2, termination_ohm=1_000_000),
    }

    trig_cfg = dict(source="CH1", slope="RISE", level_v=1.6, mode="NORM")
    timebase_cfg = dict(sec_per_div=10e-6, record_length=250_000)

    try:
        scope.open()
        idn = scope.idn()

        # apply settings
        for ch, cfg in ch_cfg.items():
            scope.set_channel(ch, **cfg)

        scope.set_trigger_edge(**trig_cfg)
        scope.set_timebase(**timebase_cfg)

        # single capture
        scope.acquire_single_opc(timeout_s=5.0)

        # fetch
        wfs = scope.fetch_waveforms(channels)

    finally:
        try:
            scope.close()
        except Exception:
            pass

    # ---- Pack + Save (no analysis) ----
    payload = {}
    payload.update(pack_settings(
        resource=resource,
        idn=idn,
        channels=channels,
        channel_config=ch_cfg,
        trigger=trig_cfg,
        timebase=timebase_cfg,
    ))
    payload.update(pack_waveforms(wfs, prefix="ch"))

    path = save_npz(
        experiment="aom_delay",
        name="raw",
        payload=payload,
        base_dir="data",
    )

    print(f"Saved: {path}")
    print(f"IDN: {idn}")


if __name__ == "__main__":
    main()
