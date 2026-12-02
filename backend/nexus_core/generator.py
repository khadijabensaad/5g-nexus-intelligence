"""Génération des datasets `synthetic_demo` (Atelier 14).

Usage :
    python -m nexus_core.generator --out ../data/synthetic --n-ue 30 --steps 1200
Produit :
    synthetic_network_metrics.csv   (toutes les colonnes du schéma commun)
    synthetic_mobility.csv          (sous-ensemble mobilité/handover, Atelier 24)
    synthetic_anomalies.csv         (sous-ensemble + labels, Atelier 25)
    synthetic_slice_load.csv        (série agrégée par slice / 5 s, Atelier 26)
    network_topology.json, network_metrics_schema.json, generation_manifest.json
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from .schema import write_schema, SCHEMA_VERSION
from .simulator import NetworkSimulator, default_anomaly_plan
from .topology import DEFAULT_TOPOLOGY

MOBILITY_COLS = ["timestamp", "source", "scenario_id", "ue_id", "gnb_id", "slice_type", "x_m", "y_m",
                 "speed_mps", "rsrp_dbm", "sinr_db", "neighbor_gnb_id", "neighbor_rsrp_dbm", "cell_load",
                 "latency_ms", "throughput_mbps", "handover_event", "handover_success", "target_gnb_id"]
ANOMALY_COLS = ["timestamp", "source", "scenario_id", "ue_id", "gnb_id", "slice_type", "latency_ms",
                "jitter_ms", "throughput_mbps", "demand_mbps", "packet_loss_pct", "cpu_pct", "mem_pct",
                "cell_load", "rsrp_dbm", "sinr_db", "is_anomaly", "anomaly_type"]

SCENARIOS = [
    # (scenario_id, load_factor, speed_factor, anomalies?)
    ("baseline", 1.0, 1.0, True),
    ("rush_hour", 1.6, 0.8, True),
    ("high_mobility", 1.1, 2.0, True),
]


def slice_load_series(df: pd.DataFrame, freq: str = "5s") -> pd.DataFrame:
    """Agrège par slice et fenêtre de temps (entrée de l'Atelier 26).

    Le trafic DDoS est exclu : ce n'est pas une demande légitime à servir.
    """
    df = df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    if "scenario_id" not in df:
        df["scenario_id"] = "real"
    df["scenario_id"] = df["scenario_id"].fillna("real")
    if "demand_mbps" not in df or df["demand_mbps"].isna().all():
        df["demand_mbps"] = df["throughput_mbps"]   # réel sans débit cible : on utilise le débit servi
    if "anomaly_type" in df:
        df = df[df["anomaly_type"].fillna("none") != "ddos_flood"]
    # 1) agrégat par seconde (somme des débits de tous les UE de la slice)
    per_ts = (df.groupby(["scenario_id", "slice_type", "timestamp"])
                .agg(n_ue=("ue_id", "nunique"), demand_mbps=("demand_mbps", "sum"),
                     throughput_mbps=("throughput_mbps", "sum"), latency_ms=("latency_ms", "mean"),
                     latency_p95_ms=("latency_ms", lambda s: s.quantile(0.95)),
                     packet_loss_pct=("packet_loss_pct", "mean"), cpu_pct=("cpu_pct", "mean"))
                .reset_index())
    # 2) moyenne sur la fenêtre -> robuste au nombre d'échantillons par fenêtre
    g = (per_ts.set_index("timestamp").groupby(["scenario_id", "slice_type"])
               [["n_ue", "demand_mbps", "throughput_mbps", "latency_ms", "latency_p95_ms", "packet_loss_pct", "cpu_pct"]]
               .resample(freq).mean().reset_index())
    g["source"] = df["source"].iloc[0] if "source" in df and len(df) else "unknown"
    return g.dropna(subset=["latency_ms"])


def generate(out_dir: str, n_ue: int = 30, steps: int = 1200, seed: int = 7,
             with_anomalies: bool = True) -> dict:
    os.makedirs(out_dir, exist_ok=True)
    rng = np.random.default_rng(seed)
    frames = []
    t0 = datetime(2026, 11, 2, 8, 0, tzinfo=timezone.utc)
    plans = {}
    for i, (sid, lf, sf, anom) in enumerate(SCENARIOS):
        plan = default_anomaly_plan(steps, n_ue, rng) if (with_anomalies and anom) else []
        plans[sid] = plan
        sim = NetworkSimulator(DEFAULT_TOPOLOGY, n_ue=n_ue, seed=seed + i, load_factor=lf, speed_factor=sf,
                               start_time=t0 + timedelta(hours=2 * i), scenario_id=sid,
                               anomaly_plan=plan)
        frames.append(sim.run(steps))
    df = pd.concat(frames, ignore_index=True)

    df.to_csv(os.path.join(out_dir, "synthetic_network_metrics.csv"), index=False)
    df[MOBILITY_COLS].to_csv(os.path.join(out_dir, "synthetic_mobility.csv"), index=False)
    df[ANOMALY_COLS].to_csv(os.path.join(out_dir, "synthetic_anomalies.csv"), index=False)
    sl = slice_load_series(df)
    sl.to_csv(os.path.join(out_dir, "synthetic_slice_load.csv"), index=False)
    with open(os.path.join(out_dir, "network_topology.json"), "w", encoding="utf-8") as f:
        json.dump(DEFAULT_TOPOLOGY, f, indent=2)
    write_schema(os.path.join(out_dir, "network_metrics_schema.json"))
    manifest = {
        "dataset": "synthetic_demo",
        "WARNING": "Données SYNTHÉTIQUES générées par simulateur. Ne pas présenter comme mesures réelles.",
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "seed": seed, "n_ue": n_ue, "steps_per_scenario_s": steps,
        "scenarios": [{"id": s[0], "load_factor": s[1], "speed_factor": s[2]} for s in SCENARIOS],
        "anomaly_plans": plans,
        "rows": {"network_metrics": int(len(df)), "slice_load": int(len(sl))},
        "rates": {"handover_event": float(df["handover_event"].mean()),
                  "is_anomaly": float(df["is_anomaly"].mean())},
        "model": "random waypoint + path loss 38.901 UMa simplifié + shadowing AR(1) σ=4dB + A3 (hyst 3dB, TTT 3s)"
                 " + file M/M/1 approchée pour la latence",
    }
    with open(os.path.join(out_dir, "generation_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    return manifest


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/synthetic")
    ap.add_argument("--n-ue", type=int, default=30)
    ap.add_argument("--steps", type=int, default=1200)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--no-anomalies", action="store_true")
    a = ap.parse_args()
    m = generate(a.out, a.n_ue, a.steps, a.seed, not a.no_anomalies)
    print(json.dumps(m["rows"]), json.dumps(m["rates"]))
