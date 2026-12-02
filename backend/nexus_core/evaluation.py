"""Évaluation des modèles entraînés sur fake metrics face aux métriques RÉELLES.

C'est l'étape « tester sur leurs métriques » : on mesure
  1. la dérive de distribution synthétique -> réel (test KS par feature) ;
  2. les performances, si des labels existent côté réel
     (ex. handovers observés dans les logs UERANSIM, fenêtres de DoS contrôlées de l'atelier 27) ;
  3. sinon, les statistiques de prédiction (taux d'alertes, probas moyennes) à interpréter.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from .features import (ANOMALY_CAT_FEATURES, ANOMALY_NUM_FEATURES, HANDOVER_FEATURES, anomaly_features,
                       handover_features)
from .training import _bin_metrics


def drift_report(train_df: pd.DataFrame, real_df: pd.DataFrame, features: list[str]) -> dict:
    out = {}
    for f in features:
        if f not in train_df or f not in real_df:
            out[f] = {"status": "absent"}
            continue
        a = pd.to_numeric(train_df[f], errors="coerce").dropna()
        b = pd.to_numeric(real_df[f], errors="coerce").dropna()
        if len(a) < 10 or len(b) < 10:
            out[f] = {"status": "insuffisant", "n_real": int(len(b))}
            continue
        ks = stats.ks_2samp(a.sample(min(20000, len(a)), random_state=0), b.sample(min(20000, len(b)), random_state=0))
        out[f] = {"ks_stat": round(float(ks.statistic), 4), "train_median": round(float(a.median()), 3),
                  "real_median": round(float(b.median()), 3),
                  "status": "OK" if ks.statistic < 0.2 else ("DÉRIVE MODÉRÉE" if ks.statistic < 0.4 else "FORTE DÉRIVE")}
    return out


def evaluate_handover_on_real(pipe, meta, real_df: pd.DataFrame, train_df: pd.DataFrame | None = None) -> dict:
    d = handover_features(real_df, with_target="handover_event" in real_df)
    p = pipe.predict_proba(d[HANDOVER_FEATURES])[:, 1]
    pred = (p >= meta.get("threshold", 0.5)).astype(int)
    rep = {"n_rows": int(len(d)), "predicted_positive_rate": round(float(pred.mean()), 4),
           "mean_probability": round(float(p.mean()), 4)}
    if "handover_soon" in d and d["handover_soon"].sum() > 0:
        rep["metrics"] = _bin_metrics(d["handover_soon"].astype(int), pred, p)
    if train_df is not None:
        rep["drift"] = drift_report(handover_features(train_df, False), d, HANDOVER_FEATURES)
    return rep


def evaluate_anomaly_on_real(pipe, meta, real_df: pd.DataFrame, train_df: pd.DataFrame | None = None) -> dict:
    d = anomaly_features(real_df)
    feats = ANOMALY_NUM_FEATURES + ANOMALY_CAT_FEATURES
    s = -pipe.decision_function(d[feats])
    pred = (s >= meta.get("threshold", 0.0)).astype(int)
    rep = {"n_rows": int(len(d)), "alert_rate": round(float(pred.mean()), 4),
           "score_quantiles": {q: round(float(np.quantile(s, q)), 4) for q in (0.5, 0.9, 0.99)}}
    if "is_anomaly" in d and d["is_anomaly"].notna().any() and d["is_anomaly"].nunique() > 1:
        rep["metrics"] = _bin_metrics(d["is_anomaly"].astype(int), pred, s)
    if train_df is not None:
        rep["drift"] = drift_report(anomaly_features(train_df), d, ANOMALY_NUM_FEATURES)
    if rep["alert_rate"] > 0.2:
        rep["recommendation"] = ("Taux d'alertes élevé : les métriques réelles diffèrent du synthétique. "
                                 "Recalibrer le seuil sur une fenêtre réelle 'normale' (POST /api/models/recalibrate) "
                                 "ou ré-entraîner avec source=real_5g.")
    return rep


def recalibrate_threshold(pipe, real_normal_df: pd.DataFrame, target_alert_rate: float = 0.02) -> float:
    """Recalibre le seuil Isolation Forest sur une période réelle jugée normale."""
    d = anomaly_features(real_normal_df)
    s = -pipe.decision_function(d[ANOMALY_NUM_FEATURES + ANOMALY_CAT_FEATURES])
    return float(np.quantile(s, 1 - target_alert_rate))
