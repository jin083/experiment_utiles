# experiment/aom_delay/meas_aom_delay.py
from __future__ import annotations

import json

from lab.instruments.tektronix.mdo4104c import MDO4104C
from lab.transport.visa import VisaTransport
from lab.data.store import save_npz


def main() -> None:
    # ---- User params ----
    ip = "192.168.0.10"  # TODO: scope IP
    resource = f"TCPIP0::{ip}::INSTR"  # Tek VXI-11
    timeout_ms = 20000

    channels = [1, 2, 3]              # CH1=TTL, CH2=RF/VCO monitor, CH3=PD
    sec_per_div = 10e-6               # 100 us window
    record_length = 250_000           # start conservative; adjust if needed

    # trigger (edge)
    trig_source = "CH1"
    trig_slope = "RISE"
    trig_level_v = 1.6                # 3.3V TTL 가정 시 중간값

    # channel settings (minimal)
    ch_settings = {
        1: dict(on=True, scale_v_per_div=1.0, termination_ohm=1_000_000),
        2: dict(on=True, scale_v_per_div=0.2, termination_ohm=50),
        3: dict(on=True, scale_v_per_div=0.2, termination_ohm=1_000_000),
    }

    # ---- Acquire ----
    io = VisaTransport(resource, timeout_ms=timeout_ms)
    scope = MDO4104C(io)

    try:
        scope.open()
        idn = scope.idn()

        # setup
        for ch, cfg in ch_settings.items():
            scope.set_channel(ch, **cfg)

        scope.set_trigger_edge(
            source=trig_source,
            slope=trig_slope,
            level_v=trig_level_v,
            mode="NORM",
        )

        scope.set_timebase(sec_per_div=sec_per_div, record_length=record_length)

        # single capture
        scope.acquire_single_opc(timeout_s=5.0)

        # fetch waveforms
        wfs = scope.fetch_waveforms(channels)

    finally:
        try:
            scope.close()
        except Exception:
            pass

    # ---- Save raw only (store) ----
    # store에 넘기기 좋은 "flat payload" 형태로 정리:
    # - 배열은 key별로 직접
    # - dict/meta는 json으로 문자열로(또는 store 내부에서 json dump 하도록)
    payload = {
        "idn": idn,
        "resource": resource,
        "timeout_ms": timeout_ms,
        "channels_json": json.dumps(channels),
        "scope_config_json": json.dumps({
            "sec_per_div": sec_per_div,
            "record_length": record_length,
            "trigger": {"source": trig_source, "slope": trig_slope, "level_v": trig_level_v},
            "channel_settings": ch_settings,
        }),
        # waveforms
        "t_ch1": wfs[1].t, "y_ch1": wfs[1].y,
        "t_ch2": wfs[2].t, "y_ch2": wfs[2].y,
        "t_ch3": wfs[3].t, "y_ch3": wfs[3].y,
        # per-channel meta
        "meta_ch1_json": json.dumps(wfs[1].meta),
        "meta_ch2_json": json.dumps(wfs[2].meta),
        "meta_ch3_json": json.dumps(wfs[3].meta),
    }

    out_path = save_npz(
        experiment="aom_delay",
        name="raw",
        payload=payload,
        # base_dir="data",  # store 기본값 쓰면 생략
    )

    print(f"Saved: {out_path}")
    print(f"IDN: {idn}")


if __name__ == "__main__":
    main()
