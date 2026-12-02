"""Atelier 26 – Optimisation dynamique des ressources entre slices.

Chaîne : métriques -> prédiction de la demande par slice (modèle A26) ->
solveur sous contraintes (programmation linéaire) -> recommandation ->
évaluation avant/après dans le Digital Twin (même graine = comparaison équitable).
La recommandation n'est appliquée au réseau réel QUE via l'API autorisée de l'équipe B/A.
"""
from __future__ import annotations

import time

import numpy as np
from scipy.optimize import linprog

from .schema import SLICE_PROFILES, SLICES
from .simulator import NetworkSimulator
from .topology import DEFAULT_TOPOLOGY

DEFAULT_MIN_SHARE = {"eMBB": 0.15, "URLLC": 0.10, "mMTC": 0.03}
HEADROOM = {"eMBB": 0.15, "URLLC": 0.40, "mMTC": 0.10}   # marge au-dessus de la demande prédite


def optimize_allocation(pred_demand: dict, capacity_mbps: float, min_share=None, priorities=None) -> dict:
    """max Σ w_s·y_s   s.c.  y_s ≤ x_s,  y_s ≤ d_s(1+h_s),  Σ x_s ≤ C,  x_s ≥ min_s·C."""
    t = time.perf_counter()
    min_share = min_share or DEFAULT_MIN_SHARE
    w = priorities or {s: SLICE_PROFILES[s]["priority"] for s in SLICES}
    n = len(SLICES)
    C = float(capacity_mbps)
    # variables : [x_0..x_2, y_0..y_2]
    c = np.concatenate([np.full(n, -1e-3), -np.array([w[s] for s in SLICES], float)])
    A, b = [], []
    for i in range(n):                 # y_i - x_i <= 0
        row = np.zeros(2 * n)
        row[n + i], row[i] = 1, -1
        A.append(row)
        b.append(0)
    row = np.zeros(2 * n)
    row[:n] = 1
    A.append(row)
    b.append(C)
    bounds = [(min_share[s] * C, C) for s in SLICES] + \
             [(0, max(pred_demand.get(s, 0.0), 0.0) * (1 + HEADROOM[s])) for s in SLICES]
    res = linprog(c, A_ub=np.array(A), b_ub=np.array(b), bounds=bounds, method="highs")
    x = res.x[:n] if res.success else np.array([C / n] * n)
    # capacité restante répartie au prorata des priorités (aucune ressource gaspillée)
    left = C - x.sum()
    if left > 1e-6:
        ww = np.array([w[s] for s in SLICES], float)
        x = x + left * ww / ww.sum()
    alloc = {s: round(float(x[i]), 2) for i, s in enumerate(SLICES)}
    return {"allocation_mbps": alloc, "allocation_share": {s: round(alloc[s] / C, 4) for s in SLICES},
            "predicted_demand_mbps": {s: round(float(pred_demand.get(s, 0)), 2) for s in SLICES},
            "capacity_mbps": C, "solver": "linprog-HiGHS", "status": res.message if res is not None else "",
            "constraints": {"min_share": min_share, "headroom": HEADROOM, "priorities": w},
            "constraints_respected": bool(sum(alloc.values()) <= C + 1e-6 and
                                          all(alloc[s] >= min_share[s] * C - 1e-6 for s in SLICES)),
            "time_ms": round((time.perf_counter() - t) * 1000, 3)}


def _kpis(df):
    out = {}
    for s in SLICES:
        d = df[df["slice_type"] == s]
        if d.empty:
            continue
        tgt = SLICE_PROFILES[s]["target_latency_ms"]
        out[s] = {"latency_mean_ms": round(float(d["latency_ms"].mean()), 3),
                  "latency_p95_ms": round(float(d["latency_ms"].quantile(0.95)), 3),
                  "throughput_mbps": round(float(d.groupby("timestamp")["throughput_mbps"].sum().mean()), 3),
                  "demand_mbps": round(float(d.groupby("timestamp")["demand_mbps"].sum().mean()), 3),
                  "packet_loss_pct": round(float(d["packet_loss_pct"].mean()), 4),
                  "sla_violation_pct": round(float((d["latency_ms"] > tgt).mean() * 100), 2)}
    return out


def evaluate_before_after(before_share: dict, after_share: dict, n_ue=40, steps=240, load_factor=1.4,
                          seed=11, topology=None) -> dict:
    kw = dict(topology=topology or DEFAULT_TOPOLOGY, n_ue=n_ue, seed=seed, load_factor=load_factor,
              scenario_id="optimization_eval", source="synthetic_demo")
    b = NetworkSimulator(allocation=before_share, **kw).run(steps)
    a = NetworkSimulator(allocation=after_share, **kw).run(steps)
    kb, ka = _kpis(b), _kpis(a)
    gain = {}
    for s in kb:
        gain[s] = {"latency_mean_pct": round(100 * (kb[s]["latency_mean_ms"] - ka[s]["latency_mean_ms"]) /
                                             max(kb[s]["latency_mean_ms"], 1e-9), 2),
                   "throughput_pct": round(100 * (ka[s]["throughput_mbps"] - kb[s]["throughput_mbps"]) /
                                           max(kb[s]["throughput_mbps"], 1e-9), 2),
                   "sla_violation_delta_pts": round(ka[s]["sla_violation_pct"] - kb[s]["sla_violation_pct"], 2)}
    return {"before": kb, "after": ka, "gain": gain,
            "setup": {"n_ue": n_ue, "steps_s": steps, "load_factor": load_factor, "seed": seed,
                      "method": "Digital Twin, même graine pour avant/après"}}
