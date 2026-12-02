"""Feature engineering partagé entre Kaggle (entraînement) et le backend (inférence).

RÈGLE : le backend appelle EXACTEMENT ces fonctions avant `pipeline.predict`,
donc les transformations sont identiques en entraînement et en production.
Les colonnes manquantes dans les données réelles deviennent NaN et sont
imputées par le pipeline scikit-learn (médianes apprises à l'entraînement).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .schema import SLICE_PROFILES

HANDOVER_HORIZON_S = 5

HANDOVER_FEATURES = ["rsrp_dbm", "neighbor_rsrp_dbm", "rsrp_delta", "delta_slope3", "rsrp_slope3",
                     "delta_mean5", "sinr_db", "speed_mps", "cell_load"]

# Uniquement des grandeurs MESURABLES sur le réseau réel (ping, iperf3, psutil)
ANOMALY_NUM_FEATURES = ["latency_ms", "jitter_ms", "packet_loss_pct", "log_throughput",
                        "throughput_ratio", "latency_ratio", "cpu_pct", "mem_pct"]
ANOMALY_CAT_FEATURES = ["slice_type"]

DEMAND_LAGS = 6
DEMAND_HORIZON = 6          # prédire la demande 6 fenêtres (30 s) à l'avance
DEMAND_FEATURES = [f"lag{i}" for i in range(1, DEMAND_LAGS + 1)] + ["roll_mean", "roll_std", "n_ue",
                                                                       "trend"]
DEMAND_CAT = ["slice_type"]


def _group_keys(df):
    return [c for c in ("scenario_id", "ue_id") if c in df and df[c].notna().any()]


def handover_features(df: pd.DataFrame, with_target: bool = True) -> pd.DataFrame:
    d = df.copy()
    d["timestamp"] = pd.to_datetime(d["timestamp"], utc=True)
    keys = _group_keys(d)
    d = d.sort_values(keys + ["timestamp"]).reset_index(drop=True)
    for c in ("rsrp_dbm", "neighbor_rsrp_dbm", "sinr_db", "speed_mps", "cell_load"):
        if c not in d:
            d[c] = np.nan
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["rsrp_delta"] = d["neighbor_rsrp_dbm"] - d["rsrp_dbm"]
    g = d.groupby(keys, sort=False)
    d["delta_slope3"] = d["rsrp_delta"] - g["rsrp_delta"].shift(3)
    d["rsrp_slope3"] = d["rsrp_dbm"] - g["rsrp_dbm"].shift(3)
    d["delta_mean5"] = g["rsrp_delta"].transform(lambda s: s.rolling(5, min_periods=1).mean())
    if with_target and "handover_event" in d:
        fut = pd.Series(0, index=d.index)
        for k in range(1, HANDOVER_HORIZON_S + 1):
            fut = fut | g["handover_event"].shift(-k).fillna(0).astype(int).values
        d["handover_soon"] = fut.astype(int)
        # on retire les fins de séries (futur inconnu)
        last = g.cumcount(ascending=False) < HANDOVER_HORIZON_S
        d = d[~last].reset_index(drop=True)
    return d


def anomaly_features(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    for c in ("latency_ms", "jitter_ms", "packet_loss_pct", "throughput_mbps", "demand_mbps",
              "cpu_pct", "mem_pct"):
        if c not in d:
            d[c] = np.nan
        d[c] = pd.to_numeric(d[c], errors="coerce")
    if "slice_type" not in d:
        d["slice_type"] = "eMBB"
    d["slice_type"] = d["slice_type"].fillna("eMBB").astype(str)
    d["log_throughput"] = np.log1p(d["throughput_mbps"].clip(lower=0))
    d["throughput_ratio"] = (d["throughput_mbps"] / (d["demand_mbps"] + 1e-3)).clip(0, 5)
    tgt = d["slice_type"].map({k: v["target_latency_ms"] for k, v in SLICE_PROFILES.items()}).fillna(20.0)
    d["latency_ratio"] = d["latency_ms"] / tgt
    return d


def demand_features(sl: pd.DataFrame, with_target: bool = True) -> pd.DataFrame:
    d = sl.copy()
    d["timestamp"] = pd.to_datetime(d["timestamp"], utc=True)
    keys = [c for c in ("scenario_id", "slice_type") if c in d]
    d = d.sort_values(keys + ["timestamp"]).reset_index(drop=True)
    g = d.groupby(keys, sort=False)["demand_mbps"]
    for i in range(1, DEMAND_LAGS + 1):
        d[f"lag{i}"] = g.shift(i - 1)          # lag1 = valeur courante (dernière observée)
    d["roll_mean"] = g.transform(lambda s: s.rolling(DEMAND_LAGS, min_periods=2).mean())
    d["roll_std"] = g.transform(lambda s: s.rolling(DEMAND_LAGS, min_periods=2).std())
    d["trend"] = d["lag1"] - d["lag3"]
    if "n_ue" not in d:
        d["n_ue"] = np.nan
    if with_target:
        d["target_next_demand"] = g.shift(-DEMAND_HORIZON)
        d = d.dropna(subset=["target_next_demand", f"lag{DEMAND_LAGS}"]).reset_index(drop=True)
    return d
