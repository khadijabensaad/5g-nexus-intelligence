"""Routes REST + WebSocket de 5G Nexus Intelligence."""
from __future__ import annotations

import asyncio
import io
import json
from typing import Any, Optional

import pandas as pd
from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import PlainTextResponse, StreamingResponse
from pydantic import BaseModel, Field

from nexus_core import generative, quantum
from nexus_core.features import HANDOVER_FEATURES, handover_features
from nexus_core.schema import SLICES, conform, schema_as_json
from nexus_core.simulator import NetworkSimulator
from nexus_core.optimizer import _kpis

from ..config import settings
from ..services.hub import records
from ..state import get_hub, ws_clients

router = APIRouter(prefix="/api")


def _guard(token: Optional[str]):
    if settings.ingest_token and token != f"Bearer {settings.ingest_token}":
        raise HTTPException(401, "token d'ingestion invalide")


# ------------------------------------------------------------------ santé / réglages
@router.get("/health")
def health():
    h = get_hub()
    return {"status": "ok", "source": h.source, "models": h.models.status, "blockchain": h.ledger.mode,
            "tick": h.tick_count}


class SourceIn(BaseModel):
    source: str = Field(pattern="^(synthetic_demo|real_5g)$")


@router.get("/settings")
def get_settings():
    h = get_hub()
    return {"data_source": h.source, "live_config": h.live_cfg, "blockchain_mode": h.ledger.mode,
            "apply_api_configured": bool(settings.apply_api_url), "capacity_mbps": settings.capacity_mbps,
            "artifacts_dir": str(settings.artifacts_dir), "data_dir": str(settings.data_dir),
            "ingest_protected": bool(settings.ingest_token), "last_real_rx": h.overview()["last_real_rx"]}


@router.post("/settings/source")
def set_source(body: SourceIn):
    return get_hub().set_source(body.source)


# ------------------------------------------------------------------ réseau
@router.get("/network/overview")
def overview():
    return get_hub().overview()


@router.get("/network/topology")
def topology():
    """Graphe complet affiché par le Digital Twin : cœur, gNB, UE, liens, mode (démo / réel)."""
    return get_hub().topology_graph()


@router.get("/network/topology/config")
def topology_config():
    return get_hub().display_topology


@router.get("/network/gnbs")
def net_gnbs():
    return get_hub().last_snapshot.get("gnbs", [])


@router.get("/network/ues")
def net_ues(slice_type: Optional[str] = None, gnb_id: Optional[str] = None):
    ues = get_hub().last_snapshot.get("ues", [])
    return [u for u in ues if (not slice_type or u["slice"] == slice_type) and (not gnb_id or u["gnb"] == gnb_id)]


@router.get("/network/links")
def net_links():
    return get_hub().links()


@router.get("/network/events")
def net_events(limit: int = 50, type: Optional[str] = None):
    ev = [e for e in get_hub().recent_events if not type or e["type"] == type]
    return ev[-limit:][::-1]


class NodeStateIn(BaseModel):
    state: Optional[str] = None   # normal | congestion | anomaly | maintenance | auto


@router.post("/network/nodes/{node_id}/state")
def net_node_state(node_id: str, body: NodeStateIn):
    if body.state not in (None, "auto", "normal", "congestion", "anomaly", "maintenance"):
        raise HTTPException(422, "état invalide")
    try:
        return get_hub().set_node_state(node_id, body.state)
    except KeyError:
        raise HTTPException(404, f"nœud inconnu : {node_id}")


@router.get("/network/snapshot")
def snapshot():
    return get_hub().last_snapshot


@router.get("/network/metrics")
def metrics(limit: int = 500, ue_id: Optional[str] = None, slice_type: Optional[str] = None):
    w = get_hub().window_df()
    if ue_id:
        w = w[w["ue_id"] == ue_id]
    if slice_type:
        w = w[w["slice_type"] == slice_type]
    return records(w.tail(limit))


# ------------------------------------------------------------------ A14 datasets
@router.get("/datasets")
def datasets():
    return get_hub().datasets_list()


@router.get("/datasets/schema")
def dataset_schema():
    return schema_as_json()


@router.get("/datasets/quality")
def dataset_quality(source: str = "synthetic_demo"):
    return get_hub().quality(source)


@router.get("/datasets/records")
def dataset_records(source: str = "synthetic_demo", page: int = 1, page_size: int = Query(50, le=500),
                    ue_id: Optional[str] = None, slice_type: Optional[str] = None,
                    start: Optional[str] = None, end: Optional[str] = None):
    return get_hub().records_page(source, page, page_size, ue_id, slice_type, start, end)


@router.get("/datasets/timeseries")
def dataset_timeseries(source: str = "synthetic_demo", freq: str = "1min", ue_id: Optional[str] = None,
                       slice_type: Optional[str] = None):
    return get_hub().timeseries(source, freq, ue_id, slice_type)


@router.get("/datasets/export")
def dataset_export(source: str = "synthetic_demo", ue_id: Optional[str] = None, slice_type: Optional[str] = None):
    df = get_hub().dataset(source)
    if ue_id:
        df = df[df["ue_id"] == ue_id]
    if slice_type:
        df = df[df["slice_type"] == slice_type]
    buf = io.StringIO()
    conform(df).to_csv(buf, index=False) if len(df) else buf.write("")
    name = "real_network_metrics.csv" if source == "real_5g" else f"{source}_network_metrics.csv"
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": f"attachment; filename={name}"})


# ------------------------------------------------------------------ ingestion réseau réel
class IngestMetrics(BaseModel):
    rows: list[dict[str, Any]]


class IngestCore(BaseModel):
    cpu_pct: Optional[float] = None
    mem_pct: Optional[float] = None
    host: Optional[str] = None
    processes: Optional[dict[str, Any]] = None


class IngestEvents(BaseModel):
    events: list[dict[str, Any]]


@router.post("/ingest/metrics")
def ingest_metrics(body: IngestMetrics, authorization: Optional[str] = Header(None)):
    _guard(authorization)
    return get_hub().ingest_metrics(body.rows)


@router.post("/ingest/core")
def ingest_core(body: IngestCore, authorization: Optional[str] = Header(None)):
    _guard(authorization)
    return get_hub().ingest_core(body.model_dump())


@router.post("/ingest/events")
def ingest_events(body: IngestEvents, authorization: Optional[str] = Header(None)):
    _guard(authorization)
    return get_hub().ingest_events(body.events)


# ------------------------------------------------------------------ A24 handover
class RowsIn(BaseModel):
    rows: list[dict[str, Any]] = []


@router.post("/ai/handover/predict")
def handover_predict(body: RowsIn):
    h = get_hub()
    pipe, meta = h.models.get("handover")
    if pipe is None:
        raise HTTPException(503, "modèle handover indisponible")
    if not body.rows:
        return list(h.latest_pred.values())
    df = pd.DataFrame(body.rows)
    if "timestamp" not in df:
        df["timestamp"] = pd.Timestamp.now(tz="UTC")
    f = handover_features(conform(df), with_target=False)
    p = pipe.predict_proba(f[HANDOVER_FEATURES])[:, 1]
    thr = float(meta.get("threshold", 0.5))
    return [{"ue_id": u, "probability": round(float(x), 4), "decision": int(x >= thr)} for u, x in zip(f["ue_id"], p)]


@router.get("/ai/handover/live")
def handover_live(ue_id: Optional[str] = None, history: int = 120):
    h = get_hub()
    out = {"latest": list(h.latest_pred.values()), "model": h.models.info()["models"]["handover"]}
    if ue_id:
        out["history"] = h.db.query("SELECT ts, probability, decision, observed, gnb_id, neighbor_gnb_id FROM predictions "
                                    "WHERE ue_id=? ORDER BY id DESC LIMIT ?", (ue_id, history))[::-1]
    # comparaison prédiction / réalité sur les prédictions dont l'horizon (5 s) est écoulé
    from datetime import datetime, timedelta, timezone
    cutoff = (datetime.now(timezone.utc) - timedelta(seconds=6)).isoformat()
    rows = h.db.query("SELECT decision, observed FROM predictions WHERE source=? AND ts < ? "
                      "ORDER BY id DESC LIMIT 20000", (h.source, cutoff))
    tp = sum(1 for r in rows if r["decision"] and r["observed"])
    fp = sum(1 for r in rows if r["decision"] and not r["observed"])
    fn = sum(1 for r in rows if not r["decision"] and r["observed"])
    tn = len(rows) - tp - fp - fn
    out["live_confusion"] = {"tp": tp, "fp": fp, "fn": fn, "tn": tn,
                             "precision": round(tp / max(tp + fp, 1), 4), "recall": round(tp / max(tp + fn, 1), 4),
                             "n": len(rows), "note": "calculé sur les prédictions en direct (source courante)"}
    return out


# ------------------------------------------------------------------ A25 anomalies
@router.post("/ai/anomaly/detect")
def anomaly_detect(body: RowsIn):
    h = get_hub()
    df = conform(pd.DataFrame(body.rows)) if body.rows else h.window_df(1)
    sc = h.score_anomalies(df)
    cols = ["ue_id", "slice_type", "anomaly_score", "is_alert", "predicted_type", "latency_ms", "packet_loss_pct"]
    return records(sc[[c for c in cols if c in sc]])


@router.get("/anomalies/alerts")
def alerts(status: Optional[str] = None, risk: Optional[str] = None, limit: int = 200):
    q, p = "SELECT * FROM alerts WHERE 1=1", []
    if status:
        q += " AND status=?"
        p.append(status)
    if risk:
        q += " AND risk=?"
        p.append(risk)
    rows = get_hub().db.query(q + " ORDER BY id DESC LIMIT ?", tuple(p + [limit]))
    for r in rows:
        r["metrics"] = json.loads(r["metrics"] or "{}")
    return rows


@router.get("/anomalies/summary")
def alerts_summary():
    db = get_hub().db
    return {"by_status": db.query("SELECT status, COUNT(*) n FROM alerts GROUP BY status"),
            "by_risk": db.query("SELECT risk, COUNT(*) n FROM alerts GROUP BY risk"),
            "by_type": db.query("SELECT predicted_type, COUNT(*) n FROM alerts GROUP BY predicted_type"),
            "by_slice": db.query("SELECT slice_type, COUNT(*) n FROM alerts GROUP BY slice_type"),
            "timeline": db.query("SELECT substr(ts,1,16) minute, COUNT(*) n, SUM(risk='critical') critical "
                                 "FROM alerts GROUP BY minute ORDER BY minute DESC LIMIT 120")[::-1]}


class AlertUpdate(BaseModel):
    status: str = Field(pattern="^(New|Investigating|Resolved)$")
    note: Optional[str] = None


@router.patch("/anomalies/alerts/{alert_id}")
def update_alert(alert_id: int, body: AlertUpdate):
    h = get_hub()
    h.db.execute("UPDATE alerts SET status=?, note=COALESCE(?, note) WHERE id=?", (body.status, body.note, alert_id))
    h.ledger.record("alert_status_change", {"alert_id": alert_id, "status": body.status, "note": body.note}, "web-ui")
    return h.db.one("SELECT * FROM alerts WHERE id=?", (alert_id,))


@router.get("/anomalies/report", response_class=PlainTextResponse)
def anomaly_report():
    h = get_hub()
    s = alerts_summary()
    meta = h.models.get("anomaly")[1]
    lines = ["# Rapport de détection d'anomalies — 5G Nexus", "",
             f"Source des données : **{h.source}**  ", f"Modèle : {meta.get('model_name')} (seuil {meta.get('threshold')})", "",
             "> Une alerte signale un comportement atypique ; elle ne constitue pas la preuve d'une attaque.", "",
             "## Répartition", ""]
    for k in ("by_risk", "by_type", "by_slice", "by_status"):
        lines.append(f"**{k}** : " + ", ".join(f"{list(r.values())[0]}={r['n']}" for r in s[k]))
    lines += ["", "## 50 dernières alertes", "", "| id | date | UE | slice | type | risque | score | statut |", "|---|---|---|---|---|---|---|---|"]
    for a in alerts(limit=50):
        lines.append(f"| {a['id']} | {a['ts'][:19]} | {a['ue_id']} | {a['slice_type']} | {a['predicted_type']} | "
                     f"{a['risk']} | {a['score']:.3f} | {a['status']} |")
    return "\n".join(lines)


# ------------------------------------------------------------------ A26 optimisation
class RecommendIn(BaseModel):
    capacity_mbps: Optional[float] = None
    demand_mbps: Optional[dict[str, float]] = None


class ShareIn(BaseModel):
    allocation_share: dict[str, float]
    before_share: Optional[dict[str, float]] = None
    confirm: bool = False
    operator: str = "web-ui"


@router.post("/ai/optimization/recommend")
def recommend(body: RecommendIn):
    return get_hub().recommend(body.capacity_mbps, body.demand_mbps)


@router.post("/ai/optimization/simulate")
def simulate_opt(body: ShareIn):
    return get_hub().simulate_optimization(body.allocation_share, body.before_share)


@router.post("/ai/optimization/apply")
def apply_opt(body: ShareIn):
    if not body.confirm:
        raise HTTPException(400, "confirmation requise (confirm=true)")
    if abs(sum(body.allocation_share.get(s, 0) for s in SLICES) - 1) > 0.02:
        raise HTTPException(400, "la somme des parts doit valoir 1")
    return get_hub().apply_allocation(body.allocation_share, body.operator)


@router.get("/ai/optimization/history")
def opt_history(limit: int = 50):
    return get_hub().db.query("SELECT * FROM optimization_actions ORDER BY id DESC LIMIT ?", (limit,))


# ------------------------------------------------------------------ A20 digital twin
SCENARIOS = [
    {"id": "baseline", "label": "Référence", "n_ue": 20, "load_factor": 1.0, "speed_factor": 1.0},
    {"id": "more_ues", "label": "2x plus d'UE", "n_ue": 40, "load_factor": 1.0, "speed_factor": 1.0},
    {"id": "rush_hour", "label": "Heure de pointe", "n_ue": 30, "load_factor": 1.7, "speed_factor": 1.0},
    {"id": "high_mobility", "label": "Forte mobilité (véhicules)", "n_ue": 30, "load_factor": 1.0, "speed_factor": 2.5},
    {"id": "stress", "label": "Stress test", "n_ue": 50, "load_factor": 2.0, "speed_factor": 1.5},
]


@router.get("/digital-twin/scenarios")
def twin_scenarios():
    return SCENARIOS


class SimulateIn(BaseModel):
    n_ue: int = Field(20, ge=1, le=200)
    load_factor: float = Field(1.0, ge=0.1, le=5)
    speed_factor: float = Field(1.0, ge=0, le=5)
    steps: int = Field(180, ge=10, le=1800)
    seed: int = 3
    anomaly: Optional[str] = None


@router.post("/digital-twin/simulate")
def twin_simulate(body: SimulateIn):
    plan = [{"type": body.anomaly, "start": body.steps // 3, "duration": body.steps // 4,
             "ues": list(range(min(3, body.n_ue))) if body.anomaly != "upf_overload" else list(range(body.n_ue))}] \
        if body.anomaly else []
    sim = NetworkSimulator(get_hub().topology, n_ue=body.n_ue, seed=body.seed, load_factor=body.load_factor,
                           speed_factor=body.speed_factor, scenario_id="what_if", anomaly_plan=plan)
    df = sim.run(body.steps)
    ts = df.groupby("timestamp").agg(latency_ms=("latency_ms", "mean"), throughput_mbps=("throughput_mbps", "sum"),
                                     loss=("packet_loss_pct", "mean"), handovers=("handover_event", "sum"))
    return {"params": body.model_dump(), "kpis": _kpis(df), "handovers": int(df.handover_event.sum()),
            "handover_success_rate": float(df.loc[df.handover_event == 1, "handover_success"].fillna(0).mean())
            if df.handover_event.sum() else None,
            "series": [{"t": i, **{k: round(float(v), 3) for k, v in r.items()}} for i, (_, r) in enumerate(ts.iterrows())],
            "final_snapshot": sim.snapshot()}


class LiveCfg(BaseModel):
    n_ue: Optional[int] = Field(None, ge=1, le=200)
    load_factor: Optional[float] = Field(None, ge=0.1, le=5)
    speed_factor: Optional[float] = Field(None, ge=0, le=5)
    auto_anomalies: Optional[bool] = None


@router.post("/digital-twin/live-config")
def twin_live_cfg(body: LiveCfg):
    return get_hub().configure_live(**body.model_dump())


class InjectIn(BaseModel):
    kind: str = Field(pattern="^(ddos_flood|latency_spike|signal_drop|upf_overload|packet_loss_burst)$")
    duration: int = Field(45, ge=5, le=600)
    n_ue: int = Field(3, ge=1, le=50)


@router.post("/digital-twin/inject")
def twin_inject(body: InjectIn):
    return get_hub().inject_anomaly(body.kind, body.duration, body.n_ue)


@router.get("/digital-twin/compare-real")
def twin_compare_real():
    h = get_hub()
    real = h.dataset("real_5g", limit=20000)
    if real.empty:
        return {"available": False, "message": "Aucune mesure Open5GS/UERANSIM reçue pour l'instant."}
    n = int(real["ue_id"].nunique())
    mix = real.groupby("ue_id")["slice_type"].first().value_counts(normalize=True).reindex(SLICES).fillna(0.01)
    twin = NetworkSimulator(h.topology, n_ue=max(n, 1), seed=5, slice_mix=tuple(mix.values)).run(240)
    k = ["latency_ms", "jitter_ms", "throughput_mbps", "packet_loss_pct"]
    out = []
    for s in SLICES:
        r, t = real[real.slice_type == s], twin[twin.slice_type == s]
        if r.empty:
            continue
        row = {"slice": s}
        for c in k:
            rv, tv = float(pd.to_numeric(r[c], errors="coerce").median()), float(t[c].median()) if len(t) else None
            row[f"real_{c}"], row[f"twin_{c}"] = round(rv, 3), (round(tv, 3) if tv is not None else None)
            row[f"err_{c}_pct"] = round(100 * (tv - rv) / max(abs(rv), 1e-6), 1) if tv is not None else None
        out.append(row)
    return {"available": True, "n_real_ue": n, "comparison": out}


# ------------------------------------------------------------------ A21 blockchain
@router.get("/blockchain/status")
def bc_status():
    return get_hub().ledger.status()


@router.get("/blockchain/events")
def bc_events(limit: int = 100, offset: int = 0, event_type: Optional[str] = None):
    return get_hub().ledger.events(limit, offset, event_type)


@router.get("/blockchain/blocks")
def bc_blocks(limit: int = 20):
    return get_hub().ledger.blocks(limit)


@router.get("/blockchain/events/{event_id}")
def bc_event(event_id: str):
    e = get_hub().ledger.event_detail(event_id)
    if not e:
        raise HTTPException(404, "événement inconnu")
    return e


class EventIdIn(BaseModel):
    event_id: str


@router.post("/blockchain/verify")
def bc_verify(body: EventIdIn):
    return get_hub().ledger.verify(body.event_id)


@router.post("/blockchain/verify-chain")
def bc_verify_chain():
    return get_hub().ledger.verify_chain()


@router.post("/blockchain/tamper-demo")
def bc_tamper(body: EventIdIn):
    return get_hub().ledger.tamper_demo(body.event_id)


@router.post("/blockchain/restore")
def bc_restore(body: EventIdIn):
    return get_hub().ledger.restore(body.event_id)


# ------------------------------------------------------------------ A23 génératif
class GenIn(BaseModel):
    kind: str = Field("metrics", pattern="^(metrics|ue|traffic|slice_config)$")
    n: int = Field(2000, ge=1, le=100000)
    slice_mix: Optional[dict[str, float]] = None
    capacity_mbps: float = 1200
    duration_s: int = Field(300, ge=10, le=3600)
    seed: int = 0


_gen_cache: dict = {}


@router.post("/generative/generate")
def gen_generate(body: GenIn):
    h = get_hub()
    if body.kind == "metrics":
        real = h.dataset("synthetic_demo")
        if "gen" not in _gen_cache:
            _gen_cache["gen"] = generative.GaussianCopulaGenerator(seed=body.seed).fit(real)
        g = _gen_cache["gen"]
        g.rng = __import__("numpy").random.default_rng(body.seed)
        synth = g.sample(body.n, body.slice_mix)
        val = generative.validate(real, synth)
        hist = {}
        import numpy as np
        rn = real[real["is_anomaly"] == 0]
        for c in generative.DEFAULT_GEN_COLUMNS:
            hi = float(rn[c].quantile(0.99))
            lo = float(rn[c].quantile(0.01))
            bins = np.linspace(lo, hi, 31)
            a, _ = np.histogram(rn[c].clip(lo, hi), bins=bins, density=True)
            b, _ = np.histogram(synth[c].clip(lo, hi), bins=bins, density=True)
            hist[c] = [{"x": round(float(bins[i]), 3), "real": round(float(a[i]), 6), "synthetic": round(float(b[i]), 6)}
                       for i in range(30)]
        h.last_generated["metrics"] = records(synth)
        h.ledger.record("dataset_generated", {"kind": "metrics", "n": body.n, "verdict": val["verdict"],
                                              "mean_ks": val["mean_ks"]}, "generated_ai")
        return {"kind": "metrics", "n": len(synth), "preview": records(synth.head(50)), "validation": val,
                "histograms": hist, "constraint_corrections": synth.attrs.get("constraint_corrections", 0),
                "method": "Copule gaussienne conditionnelle par slice"}
    if body.kind == "ue":
        df = generative.generate_ue_profiles(body.n, body.seed, body.slice_mix)
        h.last_generated["ue"] = records(df)
        return {"kind": "ue", "n": len(df), "preview": records(df.head(100)),
                "summary": df.groupby(["slice_type", "mobility"]).size().reset_index(name="n").to_dict("records")}
    if body.kind == "traffic":
        ue = generative.generate_ue_profiles(min(body.n, 200), body.seed, body.slice_mix)
        df = generative.generate_traffic(ue, body.duration_s, body.seed)
        h.last_generated["traffic"] = records(df)
        agg = df.groupby(["t_s", "slice_type"])["demand_mbps"].sum().unstack().fillna(0).reset_index()
        return {"kind": "traffic", "n": len(df), "preview": records(df.head(100)),
                "series": records(agg.iloc[::max(1, len(agg) // 300)])}
    cfgs = generative.generate_slice_config(body.capacity_mbps, max(1, min(body.n, 10)), body.seed)
    h.last_generated["slice_config"] = cfgs
    return {"kind": "slice_config", "n": len(cfgs), "configs": cfgs}


@router.get("/generative/export")
def gen_export(kind: str = "metrics"):
    h = get_hub()
    data = h.last_generated.get(kind)
    if not data:
        raise HTTPException(404, "rien à exporter : générer d'abord")
    if kind == "slice_config":
        return StreamingResponse(iter([json.dumps(data, indent=2, ensure_ascii=False)]), media_type="application/json",
                                 headers={"Content-Disposition": "attachment; filename=generated_slice_config.json"})
    buf = io.StringIO()
    pd.DataFrame(data).to_csv(buf, index=False)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": f"attachment; filename=generated_{kind}.csv"})


# ------------------------------------------------------------------ A22 quantique
class QuantumIn(BaseModel):
    demand_mbps: dict[str, float] = {"eMBB": 140, "URLLC": 60, "mMTC": 20}
    capacity_mbps: float = Field(250, gt=0)
    block_mbps: float = Field(50, gt=0)
    p_layers: int = Field(2, ge=1, le=5)
    weights: Optional[dict[str, float]] = None
    seed: int = 1


@router.post("/quantum/compare")
async def quantum_compare(body: QuantumIn):
    if body.capacity_mbps / body.block_mbps > 15:
        raise HTTPException(400, "trop de blocs : augmenter block_mbps (max 15 blocs)")
    res = await asyncio.to_thread(quantum.compare_solvers, body.demand_mbps, body.capacity_mbps, body.weights,
                                  body.block_mbps, 2, body.p_layers, body.seed)
    get_hub().ledger.record("quantum_run", {"demand": body.demand_mbps, "results": [
        {k: r[k] for k in ("solver", "utility", "time_ms", "gap_to_optimum_pct")} for r in res["results"]]}, "nexus-backend")
    return res


# ------------------------------------------------------------------ modèles
@router.get("/models/status")
def models_status():
    return get_hub().models.info()


@router.get("/models/{key}/metadata")
def model_meta(key: str):
    m = get_hub().models.meta.get(key)
    if m is None:
        raise HTTPException(404, "modèle inconnu")
    return m


@router.post("/models/reload")
def models_reload():
    return {"status": get_hub().models.load()}


@router.post("/models/train")
def models_train(bg: BackgroundTasks):
    bg.add_task(get_hub().models.train_locally)
    return {"status": "training_started"}


@router.post("/models/evaluate-real")
async def models_eval_real():
    return await asyncio.to_thread(get_hub().evaluate_real)


class RecalIn(BaseModel):
    minutes: int = 10
    target_alert_rate: float = Field(0.02, gt=0, lt=0.5)


@router.post("/models/recalibrate")
def models_recal(body: RecalIn):
    return get_hub().recalibrate(body.minutes, body.target_alert_rate)


# ------------------------------------------------------------------ WebSocket
ws_router = APIRouter()


@ws_router.websocket("/ws/live")
async def ws_live(ws: WebSocket):
    await ws.accept()
    q: asyncio.Queue = asyncio.Queue(maxsize=5)
    ws_clients.add(q)
    try:
        snap = get_hub().last_snapshot
        if snap:
            await ws.send_text(json.dumps(snap, default=str))
        while True:
            msg = await q.get()
            await ws.send_text(msg)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        ws_clients.discard(q)
