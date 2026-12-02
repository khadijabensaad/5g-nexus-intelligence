"""Schéma de données commun 5G Nexus (Atelier 14).

Toutes les sources (synthetic_demo, kaggle_public, real_5g) sont converties vers
ce schéma AVANT d'entrer dans les modèles. C'est ce qui permet d'entraîner sur
des fausses métriques puis de tester sur les métriques réelles d'Open5GS/UERANSIM
sans changer le code des modèles.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, asdict

import numpy as np
import pandas as pd

SCHEMA_VERSION = "1.0.0"

# Sources autorisées : la provenance est TOUJOURS visible dans les données.
SOURCES = ("synthetic_demo", "kaggle_public", "generated_ai", "real_5g")

SLICES = ("eMBB", "URLLC", "mMTC")

# Profils de slices (valeurs cibles documentées, cf. 3GPP TS 23.501 / 22.261, ordre de grandeur)
SLICE_PROFILES = {
    "eMBB": {"sst": 1, "sd": "000001", "five_qi": 9, "target_latency_ms": 20.0,
             "target_throughput_mbps": 50.0, "max_loss_pct": 1.0, "priority": 2},
    "URLLC": {"sst": 2, "sd": "000002", "five_qi": 82, "target_latency_ms": 5.0,
              "target_throughput_mbps": 5.0, "max_loss_pct": 0.01, "priority": 3},
    "mMTC": {"sst": 3, "sd": "000003", "five_qi": 79, "target_latency_ms": 100.0,
             "target_throughput_mbps": 0.2, "max_loss_pct": 2.0, "priority": 1},
}

ANOMALY_TYPES = ("none", "ddos_flood", "latency_spike", "signal_drop",
                 "upf_overload", "packet_loss_burst")


@dataclass
class Column:
    name: str
    dtype: str          # "float" | "int" | "str" | "datetime"
    unit: str
    description: str
    min: float | None = None
    max: float | None = None
    required: bool = True
    real_5g_origin: str = ""   # d'où vient la valeur dans le réseau réel


COLUMNS: list[Column] = [
    Column("timestamp", "datetime", "ISO-8601", "Horodatage de la mesure (UTC)",
           real_5g_origin="horloge du collecteur"),
    Column("source", "str", "-", "Provenance : synthetic_demo / kaggle_public / generated_ai / real_5g",
           real_5g_origin="fixé à real_5g par le collecteur"),
    Column("scenario_id", "str", "-", "Identifiant d'épisode/scénario", required=False,
           real_5g_origin="nom du test lancé par l'équipe B"),
    Column("ue_id", "str", "-", "Identifiant UE (ex: ue-001)", real_5g_origin="IMSI UERANSIM"),
    Column("imsi", "str", "-", "IMSI", required=False, real_5g_origin="config UE UERANSIM (supi)"),
    Column("gnb_id", "str", "-", "gNodeB serveur", real_5g_origin="logs UERANSIM / AMF (NGAP)"),
    Column("slice_type", "str", "-", "eMBB / URLLC / mMTC", real_5g_origin="S-NSSAI (sst) de la session PDU"),
    Column("sst", "int", "-", "Slice/Service Type", 1, 3, real_5g_origin="config UE / SMF"),
    Column("x_m", "float", "m", "Position X de l'UE", -2000, 2000, required=False,
           real_5g_origin="scénario de mobilité (UERANSIM ne simule pas la position)"),
    Column("y_m", "float", "m", "Position Y de l'UE", -2000, 2000, required=False,
           real_5g_origin="scénario de mobilité"),
    Column("speed_mps", "float", "m/s", "Vitesse de l'UE", 0, 60, required=False,
           real_5g_origin="scénario de mobilité"),
    Column("rsrp_dbm", "float", "dBm", "RSRP cellule serveuse", -140, -40, required=False,
           real_5g_origin="calculé par le Digital Twin (UERANSIM n'a pas de canal radio réel)"),
    Column("sinr_db", "float", "dB", "SINR", -10, 40, required=False, real_5g_origin="Digital Twin"),
    Column("neighbor_gnb_id", "str", "-", "Meilleure cellule voisine", required=False,
           real_5g_origin="Digital Twin"),
    Column("neighbor_rsrp_dbm", "float", "dBm", "RSRP meilleure voisine", -140, -40, required=False,
           real_5g_origin="Digital Twin"),
    Column("latency_ms", "float", "ms", "Latence aller-retour", 0, 5000,
           real_5g_origin="ping -I uesimtun0 vers le DN"),
    Column("jitter_ms", "float", "ms", "Gigue", 0, 2000, real_5g_origin="iperf3 -u (jitter) ou écart-type ping"),
    Column("throughput_mbps", "float", "Mbps", "Débit mesuré", 0, 10000,
           real_5g_origin="iperf3 via uesimtun0"),
    Column("demand_mbps", "float", "Mbps", "Débit demandé par l'application", 0, 10000, required=False,
           real_5g_origin="débit cible iperf3 (-b)"),
    Column("packet_loss_pct", "float", "%", "Pertes paquets", 0, 100,
           real_5g_origin="ping / iperf3 -u"),
    Column("cpu_pct", "float", "%", "CPU du cœur (UPF/AMF)", 0, 100,
           real_5g_origin="psutil / docker stats sur la VM Open5GS"),
    Column("mem_pct", "float", "%", "Mémoire du cœur", 0, 100,
           real_5g_origin="psutil / docker stats"),
    Column("cell_load", "float", "ratio", "Charge de la cellule serveuse (0-1+)", 0, 3, required=False,
           real_5g_origin="somme des débits UE du gNB / capacité configurée"),
    Column("handover_event", "int", "0/1", "Un handover a eu lieu à cet instant", 0, 1,
           real_5g_origin="logs UERANSIM gNB/UE (handover, release, re-registration)"),
    Column("handover_success", "int", "0/1", "Succès du handover (si event=1)", 0, 1, required=False,
           real_5g_origin="logs AMF (Handover Notify / échec)"),
    Column("target_gnb_id", "str", "-", "gNB cible du handover", required=False,
           real_5g_origin="logs UERANSIM"),
    Column("is_anomaly", "int", "0/1", "Label d'anomalie (connu seulement en synthétique/tests contrôlés)",
           0, 1, required=False, real_5g_origin="tests contrôlés de l'équipe B (ex: DoS atelier 27)"),
    Column("anomaly_type", "str", "-", "Type d'anomalie injectée", required=False,
           real_5g_origin="journal des tests contrôlés"),
]

COLUMN_NAMES = [c.name for c in COLUMNS]
REQUIRED = [c.name for c in COLUMNS if c.required]


def schema_as_json() -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "sources": list(SOURCES),
        "slices": SLICE_PROFILES,
        "anomaly_types": list(ANOMALY_TYPES),
        "columns": [asdict(c) for c in COLUMNS],
    }


def write_schema(path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(schema_as_json(), f, indent=2, ensure_ascii=False)


def conform(df: pd.DataFrame, source: str | None = None) -> pd.DataFrame:
    """Met n'importe quel DataFrame au format commun (colonnes manquantes -> NaN)."""
    out = df.copy()
    if source is not None:
        out["source"] = source
    for c in COLUMNS:
        if c.name not in out.columns:
            out[c.name] = np.nan
    if "sst" in out and out["sst"].isna().any() and "slice_type" in out:
        out["sst"] = out["sst"].fillna(out["slice_type"].map({k: v["sst"] for k, v in SLICE_PROFILES.items()}))
    out["timestamp"] = pd.to_datetime(out["timestamp"], utc=True, errors="coerce")
    return out[COLUMN_NAMES + [c for c in out.columns if c not in COLUMN_NAMES]]


def quality_report(df: pd.DataFrame) -> dict:
    """Rapport qualité : manquants, doublons, hors-bornes, provenance (Atelier 14)."""
    rep: dict = {"n_rows": int(len(df)), "n_columns": int(df.shape[1]), "columns": {}}
    rep["duplicates"] = int(df.duplicated(subset=[c for c in ("timestamp", "ue_id") if c in df]).sum())
    rep["sources"] = df["source"].fillna("unknown").value_counts().to_dict() if "source" in df else {}
    if "ue_id" in df:
        rep["n_ue"] = int(df["ue_id"].nunique())
    if "gnb_id" in df:
        rep["n_gnb"] = int(df["gnb_id"].nunique())
    if "timestamp" in df and len(df):
        ts = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
        rep["period"] = {"start": str(ts.min()), "end": str(ts.max())}
    total_missing = 0
    for c in COLUMNS:
        if c.name not in df:
            continue
        s = df[c.name]
        miss = int(s.isna().sum())
        total_missing += miss
        info = {"missing": miss, "missing_pct": round(100 * miss / max(len(df), 1), 2)}
        if c.dtype in ("float", "int") and c.min is not None:
            v = pd.to_numeric(s, errors="coerce")
            info["out_of_range"] = int(((v < c.min) | (v > c.max)).sum())
            info["mean"] = None if v.dropna().empty else round(float(v.mean()), 3)
        rep["columns"][c.name] = info
    rep["missing_pct_total"] = round(100 * total_missing / max(df.size, 1), 3)
    rep["required_ok"] = all(r in df.columns for r in REQUIRED)
    return rep


def clean(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Nettoyage documenté. Retourne (df_propre, journal des transformations)."""
    log: list[str] = []
    out = df.copy()
    n0 = len(out)
    out = out.drop_duplicates(subset=["timestamp", "ue_id"])
    log.append(f"doublons (timestamp, ue_id) supprimés: {n0 - len(out)}")
    out = out.dropna(subset=["timestamp", "ue_id"])
    for c in COLUMNS:
        if c.name in out and c.dtype in ("float", "int") and c.min is not None:
            v = pd.to_numeric(out[c.name], errors="coerce")
            bad = (v < c.min) | (v > c.max)
            if bad.any():
                log.append(f"{c.name}: {int(bad.sum())} valeurs hors [{c.min},{c.max}] -> NaN")
                v[bad] = np.nan
            out[c.name] = v
    # imputation par UE (interpolation temporelle) puis médiane par slice
    out = out.sort_values(["ue_id", "timestamp"])
    num = [c.name for c in COLUMNS if c.dtype == "float" and c.name in out]
    before = int(out[num].isna().sum().sum())
    out[num] = out.groupby("ue_id")[num].transform(lambda s: s.interpolate(limit=5, limit_direction="both"))
    if "slice_type" in out:
        for c in num:
            out[c] = out[c].fillna(out.groupby("slice_type")[c].transform("median"))
    log.append(f"valeurs numériques imputées: {before - int(out[num].isna().sum().sum())}")
    return out.reset_index(drop=True), log
