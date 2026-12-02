"""Entraînement, comparaison et export des modèles (Ateliers 24, 25, 26).

Ce module est exécuté :
  * dans les notebooks Kaggle (code embarqué dans le notebook) ;
  * sur la VM / Windows via `python -m nexus_core.training --data ... --out ...`
    (repli si les artefacts Kaggle ne sont pas encore disponibles).

Chaque export = pipeline scikit-learn COMPLET (imputation + encodage + normalisation
+ modèle) + model_metadata JSON (atelier, date, provenance, colonnes, version, métriques).
"""
from __future__ import annotations

import argparse
import json
import os
import time
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import (HistGradientBoostingClassifier, HistGradientBoostingRegressor,
                              IsolationForest, RandomForestClassifier, RandomForestRegressor)
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import (confusion_matrix, f1_score, mean_absolute_error, mean_squared_error,
                             precision_recall_curve, precision_score, r2_score, recall_score,
                             roc_auc_score, classification_report)
from sklearn.model_selection import GroupShuffleSplit
from sklearn.neighbors import LocalOutlierFactor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .features import (DEMAND_HORIZON, ANOMALY_CAT_FEATURES, ANOMALY_NUM_FEATURES, DEMAND_CAT, DEMAND_FEATURES,
                       HANDOVER_FEATURES, HANDOVER_HORIZON_S, anomaly_features, demand_features,
                       handover_features)
from .schema import SCHEMA_VERSION

try:  # XGBoost est disponible sur Kaggle ; optionnel ailleurs
    from xgboost import XGBClassifier, XGBRegressor  # type: ignore
    HAS_XGB = True
except Exception:  # pragma: no cover
    HAS_XGB = False

SEED = 42


def _num_pipe():
    return Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())])


def _cat_pipe():
    return Pipeline([("imp", SimpleImputer(strategy="most_frequent")),
                     ("oh", OneHotEncoder(handle_unknown="ignore"))])


def _best_threshold(y, p):
    pr, rc, th = precision_recall_curve(y, p)
    f1 = 2 * pr * rc / np.maximum(pr + rc, 1e-9)
    i = int(np.nanargmax(f1[:-1])) if len(th) else 0
    return float(th[i]) if len(th) else 0.5


def _bin_metrics(y, pred, proba=None):
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    m = {"precision": precision_score(y, pred, zero_division=0), "recall": recall_score(y, pred, zero_division=0),
         "f1": f1_score(y, pred, zero_division=0), "false_positive_rate": fp / max(fp + tn, 1),
         "detection_rate": tp / max(tp + fn, 1), "confusion_matrix": [[int(tn), int(fp)], [int(fn), int(tp)]],
         "support_pos": int(tp + fn), "support_neg": int(tn + fp)}
    if proba is not None and len(np.unique(y)) > 1:
        m["roc_auc"] = roc_auc_score(y, proba)
    return {k: (round(float(v), 4) if isinstance(v, (float, np.floating)) else v) for k, v in m.items()}


def _meta(workshop, name, data_source, features, metrics, extra=None):
    md = {
        "workshop": workshop, "model_name": name, "model_version": "1.0.0",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "dataset_provenance": data_source,
        "data_nature": "synthetic" if "synthetic" in data_source else (
            "real_5g" if "real" in data_source else "public"),
        "expected_columns": features, "metrics": metrics, "schema_version": SCHEMA_VERSION,
        "sklearn_version": sklearn.__version__, "numpy_version": np.__version__,
    }
    if extra:
        md.update(extra)
    return md


def _split_groups(df, test_size=0.25):
    if "scenario_id" not in df:
        df = df.assign(scenario_id="real")
    df["scenario_id"] = df["scenario_id"].fillna("real")
    groups = (df["scenario_id"].astype(str) + "|" + df["ue_id"].astype(str)) if "ue_id" in df else df["scenario_id"]
    gss = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=SEED)
    tr, te = next(gss.split(df, groups=groups))
    return df.iloc[tr].reset_index(drop=True), df.iloc[te].reset_index(drop=True)


# =========================================================== Atelier 24
def train_handover(metrics_df: pd.DataFrame, data_source="synthetic_demo", max_rows=150_000):
    d = handover_features(metrics_df, with_target=True)
    if len(d) > max_rows:
        d = d.sample(max_rows, random_state=SEED)
    train, test = _split_groups(d)
    train, val = _split_groups(train, 0.2)
    X_tr, y_tr = train[HANDOVER_FEATURES], train["handover_soon"]
    X_va, y_va = val[HANDOVER_FEATURES], val["handover_soon"]
    X_te, y_te = test[HANDOVER_FEATURES], test["handover_soon"]
    pre = ColumnTransformer([("num", _num_pipe(), HANDOVER_FEATURES)])

    candidates = {
        "logistic_regression": LogisticRegression(max_iter=2000, class_weight="balanced"),
        "random_forest": RandomForestClassifier(n_estimators=200, max_depth=14, min_samples_leaf=3,
                                                class_weight="balanced_subsample", n_jobs=-1, random_state=SEED),
        "hist_gradient_boosting": HistGradientBoostingClassifier(max_iter=300, learning_rate=0.08,
                                                                 class_weight="balanced", random_state=SEED),
    }
    if HAS_XGB:
        spw = float((y_tr == 0).sum() / max((y_tr == 1).sum(), 1))
        candidates["xgboost"] = XGBClassifier(n_estimators=300, max_depth=6, learning_rate=0.08,
                                              scale_pos_weight=spw, eval_metric="logloss", n_jobs=-1)
    results, fitted = {}, {}
    # baseline règle A3 « naïve » : voisine meilleure que la serveuse
    base_pred = (X_te["rsrp_delta"] > 0).astype(int)
    results["baseline_rule_delta>0"] = _bin_metrics(y_te, base_pred)
    for name, clf in candidates.items():
        t = time.time()
        pipe = Pipeline([("pre", pre), ("clf", clf)]).fit(X_tr, y_tr)
        thr = _best_threshold(y_va, pipe.predict_proba(X_va)[:, 1])
        p = pipe.predict_proba(X_te)[:, 1]
        m = _bin_metrics(y_te, (p >= thr).astype(int), p)
        m["threshold"] = round(thr, 4)
        m["train_time_s"] = round(time.time() - t, 2)
        results[name], fitted[name] = m, (pipe, thr)
    best = max(fitted, key=lambda k: results[k]["f1"])
    pipe, thr = fitted[best]
    fi = {}
    clf = pipe.named_steps["clf"]
    if hasattr(clf, "feature_importances_"):
        fi = dict(sorted(zip(HANDOVER_FEATURES, map(float, clf.feature_importances_)), key=lambda x: -x[1]))
    meta = _meta("A24", f"handover_{best}", data_source, HANDOVER_FEATURES, results[best],
                 {"target": f"handover_soon (handover dans les {HANDOVER_HORIZON_S} prochaines secondes)",
                  "threshold": thr, "comparison": results, "feature_importance": fi,
                  "split": "GroupShuffleSplit par (scenario, UE) : aucun UE commun entre train et test",
                  "n_train": int(len(train)), "n_test": int(len(test)),
                  "positive_rate": round(float(d["handover_soon"].mean()), 4)})
    return pipe, meta


# =========================================================== Atelier 25
def train_anomaly(metrics_df: pd.DataFrame, data_source="synthetic_demo", max_rows=150_000):
    d = anomaly_features(metrics_df)
    if len(d) > max_rows:
        d = d.sample(max_rows, random_state=SEED)
    feats = ANOMALY_NUM_FEATURES + ANOMALY_CAT_FEATURES
    train, test = _split_groups(d)
    train, val = _split_groups(train, 0.2)
    has_labels = "is_anomaly" in d and d["is_anomaly"].notna().any()
    pre = ColumnTransformer([("num", _num_pipe(), ANOMALY_NUM_FEATURES), ("cat", _cat_pipe(), ANOMALY_CAT_FEATURES)])
    results = {}

    # --- Isolation Forest (non supervisé) : entraîné sur le trafic supposé normal
    normal_tr = train[train["is_anomaly"] == 0] if has_labels else train
    t = time.time()
    iso = Pipeline([("pre", pre), ("iso", IsolationForest(n_estimators=300, contamination="auto",
                                                          random_state=SEED, n_jobs=-1))])
    iso.fit(normal_tr[feats])
    # score > 0 = plus anormal
    s_va = -iso.decision_function(val[feats])
    s_te = -iso.decision_function(test[feats])
    thr_iso = _best_threshold(val["is_anomaly"], s_va) if has_labels else float(np.quantile(s_va, 0.97))
    if has_labels:
        results["isolation_forest"] = _bin_metrics(test["is_anomaly"], (s_te >= thr_iso).astype(int), s_te)
        results["isolation_forest"]["threshold"] = round(thr_iso, 4)
        results["isolation_forest"]["train_time_s"] = round(time.time() - t, 2)

    # --- Local Outlier Factor (novelty) sur échantillon (coûteux en mémoire)
    if has_labels:
        t = time.time()
        lof = Pipeline([("pre", pre), ("lof", LocalOutlierFactor(n_neighbors=35, novelty=True))])
        lof.fit(normal_tr[feats].sample(min(20000, len(normal_tr)), random_state=SEED))
        lv, lt = -lof.decision_function(val[feats]), -lof.decision_function(test[feats])
        th = _best_threshold(val["is_anomaly"], lv)
        results["local_outlier_factor"] = _bin_metrics(test["is_anomaly"], (lt >= th).astype(int), lt)
        results["local_outlier_factor"]["train_time_s"] = round(time.time() - t, 2)

    # --- Random Forest supervisé (type d'anomalie) si labels
    clf_pipe, clf_meta = None, None
    if has_labels and train["anomaly_type"].nunique() > 1:
        t = time.time()
        clf_pipe = Pipeline([("pre", pre), ("rf", RandomForestClassifier(
            n_estimators=250, max_depth=16, class_weight="balanced_subsample", n_jobs=-1, random_state=SEED))])
        clf_pipe.fit(train[feats], train["anomaly_type"])
        pred_t = clf_pipe.predict(test[feats])
        pbin = (pred_t != "none").astype(int)
        proba = 1 - clf_pipe.predict_proba(test[feats])[:, list(clf_pipe.classes_).index("none")]
        results["random_forest_supervised"] = _bin_metrics(test["is_anomaly"], pbin, proba)
        results["random_forest_supervised"]["train_time_s"] = round(time.time() - t, 2)
        rep = classification_report(test["anomaly_type"], pred_t, output_dict=True, zero_division=0)
        clf_meta = _meta("A25", "anomaly_type_random_forest", data_source, feats,
                         results["random_forest_supervised"],
                         {"classes": list(map(str, clf_pipe.classes_)),
                          "per_class": {k: {kk: round(float(vv), 4) for kk, vv in v.items()}
                                        for k, v in rep.items() if isinstance(v, dict)}})
    iso_meta = _meta("A25", "anomaly_isolation_forest", data_source, feats, results.get("isolation_forest", {}),
                     {"threshold": thr_iso, "score": "score = -decision_function ; anomalie si score >= threshold",
                      "comparison": results, "anomaly_rate": round(float(d.get("is_anomaly", pd.Series([0])).mean()), 4),
                      "warning": "Une anomalie = comportement atypique, PAS une attaque confirmée."})
    return iso, iso_meta, clf_pipe, clf_meta


# =========================================================== Atelier 26
def train_demand(slice_load_df: pd.DataFrame, data_source="synthetic_demo"):
    d = demand_features(slice_load_df, with_target=True)
    feats = DEMAND_FEATURES + DEMAND_CAT
    # split chronologique : 75 % premiers points de chaque série -> train
    d["rank"] = d.groupby([c for c in ("scenario_id", "slice_type") if c in d]).cumcount()
    d["n"] = d.groupby([c for c in ("scenario_id", "slice_type") if c in d])["rank"].transform("max") + 1
    tr, te = d[d["rank"] < 0.75 * d["n"]], d[d["rank"] >= 0.75 * d["n"]]
    pre = ColumnTransformer([("num", _num_pipe(), DEMAND_FEATURES), ("cat", _cat_pipe(), DEMAND_CAT)])
    cands = {"linear_regression": LinearRegression(),
             "random_forest": RandomForestRegressor(n_estimators=300, min_samples_leaf=2, n_jobs=-1, random_state=SEED),
             "hist_gradient_boosting": HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, random_state=SEED)}
    if HAS_XGB:
        cands["xgboost"] = XGBRegressor(n_estimators=400, max_depth=5, learning_rate=0.05, n_jobs=-1)

    def reg_m(y, p):
        return {"mae": round(float(mean_absolute_error(y, p)), 4),
                "rmse": round(float(np.sqrt(mean_squared_error(y, p))), 4),
                "r2": round(float(r2_score(y, p)), 4),
                "mape_pct": round(float(np.mean(np.abs(y - p) / np.maximum(np.abs(y), 1e-3)) * 100), 2)}
    results = {"baseline_persistence(lag1)": reg_m(te["target_next_demand"], te["lag1"])}
    fitted = {}
    for name, m in cands.items():
        t = time.time()
        pipe = Pipeline([("pre", pre), ("reg", m)]).fit(tr[feats], tr["target_next_demand"])
        results[name] = reg_m(te["target_next_demand"], pipe.predict(te[feats]))
        results[name]["train_time_s"] = round(time.time() - t, 2)
        fitted[name] = pipe
    # sélection : somme des rangs MAE (gros débits eMBB) + MAPE (petits débits mMTC)
    rk_mae = {k: r for r, k in enumerate(sorted(fitted, key=lambda k: results[k]["mae"]))}
    rk_mape = {k: r for r, k in enumerate(sorted(fitted, key=lambda k: results[k]["mape_pct"]))}
    best = min(fitted, key=lambda k: (rk_mae[k] + rk_mape[k], results[k]["mae"]))
    meta = _meta("A26", f"slice_demand_{best}", data_source, feats, results[best],
                 {"target": f"demande moyenne de la slice à t+{DEMAND_HORIZON} fenêtres de 5 s (Mbps)", "horizon_windows": DEMAND_HORIZON, "comparison": results,
                  "split": "chronologique (75% / 25%) par série", "n_train": int(len(tr)), "n_test": int(len(te))})
    return fitted[best], meta


# =========================================================== export
def save(pipe, meta, out_dir, filename):
    os.makedirs(out_dir, exist_ok=True)
    joblib.dump(pipe, os.path.join(out_dir, f"{filename}.joblib"))
    with open(os.path.join(out_dir, f"{filename}.metadata.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False, default=str)


def train_all(data_dir: str, out_dir: str, data_source="synthetic_demo") -> dict:
    m = pd.read_csv(os.path.join(data_dir, "synthetic_network_metrics.csv"))
    sl = pd.read_csv(os.path.join(data_dir, "synthetic_slice_load.csv"))
    summary = {}
    p, md = train_handover(m, data_source)
    save(p, md, out_dir, "handover_pipeline")
    summary["handover"] = md["metrics"]
    iso, imd, clf, cmd = train_anomaly(m, data_source)
    save(iso, imd, out_dir, "anomaly_pipeline")
    summary["anomaly"] = imd["metrics"]
    if clf is not None:
        save(clf, cmd, out_dir, "anomaly_classifier")
    dp, dmd = train_demand(sl, data_source)
    save(dp, dmd, out_dir, "resource_prediction_pipeline")
    summary["demand"] = dmd["metrics"]
    with open(os.path.join(out_dir, "model_metadata.json"), "w", encoding="utf-8") as f:
        json.dump({"generated_at": datetime.now(timezone.utc).isoformat(), "data_source": data_source,
                   "sklearn_version": sklearn.__version__, "summary": summary}, f, indent=2)
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="../data/synthetic")
    ap.add_argument("--out", default="artifacts")
    ap.add_argument("--source", default="synthetic_demo")
    a = ap.parse_args()
    print(json.dumps(train_all(a.data, a.out, a.source), indent=2))
