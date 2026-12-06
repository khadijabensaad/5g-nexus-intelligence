"""Tests de validation (pytest ou `python tests/test_core.py`)."""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from nexus_core.features import HANDOVER_FEATURES, handover_features  # noqa: E402
from nexus_core.generative import GaussianCopulaGenerator, validate  # noqa: E402
from nexus_core.optimizer import optimize_allocation  # noqa: E402
from nexus_core.quantum import compare_solvers  # noqa: E402
from nexus_core.schema import COLUMN_NAMES, clean, conform, quality_report  # noqa: E402
from nexus_core.simulator import NetworkSimulator  # noqa: E402


def _sim(n=10, steps=120, **kw):
    return NetworkSimulator(n_ue=n, seed=1, **kw).run(steps)


def test_simulator_schema():
    df = _sim()
    assert set(COLUMN_NAMES) <= set(df.columns)
    assert (df["source"] == "synthetic_demo").all()
    assert df["latency_ms"].between(0, 5000).all()
    assert quality_report(df)["required_ok"]


def test_clean_handles_dirty_data():
    df = _sim()
    df.loc[:5, "latency_ms"] = np.nan
    df.loc[6:8, "rsrp_dbm"] = 0.0
    out, log = clean(pd.concat([df, df.head(3)]))
    assert out["latency_ms"].isna().sum() == 0
    assert len(out) == len(df)
    assert any("hors" in l for l in log)


def test_handover_features_no_leak():
    f = handover_features(_sim(steps=60))
    assert "handover_soon" in f and set(HANDOVER_FEATURES) <= set(f.columns)


def test_real_rows_conform():
    real = pd.DataFrame([{"ue_id": "imsi-1", "latency_ms": 20, "timestamp": "2026-11-30T10:00:00Z"}])
    c = conform(real, source="real_5g")
    assert c["source"].iloc[0] == "real_5g" and "rsrp_dbm" in c


def test_optimizer_constraints():
    r = optimize_allocation({"eMBB": 900, "URLLC": 80, "mMTC": 5}, 1200)
    assert r["constraints_respected"]
    assert abs(sum(r["allocation_mbps"].values()) - 1200) < 1


def test_quantum_matches_optimum():
    r = compare_solvers({"eMBB": 140, "URLLC": 60, "mMTC": 20}, 200)
    opt = r["results"][0]["utility"]
    assert all(x["feasible"] for x in r["results"])
    assert r["results"][-1]["utility"] <= opt + 1e-9


def test_generative_validation():
    df = _sim(n=20, steps=200)
    s = GaussianCopulaGenerator().fit(df).sample(1000)
    v = validate(df, s)
    assert v["mean_ks"] < 0.15 and (s["source"] == "generated_ai").all()


def test_ledger_detects_tampering():
    from app.storage.db import DB
    from app.services.ledger import LocalLedger
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        db = DB(Path(d) / "t.db")
        led = LocalLedger(db)
        eid = led.record("anomaly_alert", {"latency_ms": 250.0}, "test")
        assert led.verify(eid)["integrity_ok"]
        led.tamper_demo(eid)
        assert not led.verify(eid)["integrity_ok"]
        led.restore(eid)
        assert led.verify(eid)["integrity_ok"] and led.verify_chain()["chain_ok"]
        db.close()



def test_snapshot_topology_and_real_mode():
    """Topologie servie dès le démarrage ; mode réel : topologie du labo, UE conservés entre deux envois."""
    import os
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        os.environ["NEXUS_DB_PATH"] = str(Path(d) / "hub.db")
        from importlib import reload
        import app.config as cfg
        reload(cfg)
        from app.services.hub import Hub
        h = Hub(cfg.settings)
        assert h.last_snapshot["gnbs"] and h.last_snapshot["mode"] == "demo"
        h.tick()
        g = h.topology_graph()
        assert g["links"] and g["core"]["id"]
        h.set_source("real_5g")
        assert [x["id"] for x in h.last_snapshot["gnbs"]] == ["gnb-1"]
        h.ingest_metrics([{"ue_id": "imsi-1", "sst": 1, "latency_ms": 20, "throughput_mbps": 10, "packet_loss_pct": 0}])
        s = h.tick()
        assert len(s["ues"]) == 1 and s["ues"][0]["position_kind"] == "schematic"
        s = h.tick()                      # pas de nouvelle mesure : le dernier état reste affiché
        assert len(s["ues"]) == 1 and "measure_age_s" in s
        h.db.close()


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK", name)
