"""Hub central : boucle temps réel, sources de données, inférence IA, alertes, blockchain.

Mode `synthetic_demo` : le Digital Twin produit des fake metrics chaque seconde.
Mode `real_5g`       : le collecteur (VM UERANSIM/Open5GS) POSTe les mesures réelles sur
                        /api/ingest/* ; le Digital Twin continue de tourner pour fournir
                        les grandeurs radio qu'UERANSIM ne simule pas (RSRP, SINR, position).
Le reste de la chaîne (features, modèles, alertes, blockchain, UI) est IDENTIQUE.
"""
from __future__ import annotations

import json
import logging
import threading
import time
import urllib.request
from collections import deque
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from nexus_core.evaluation import evaluate_anomaly_on_real, evaluate_handover_on_real, recalibrate_threshold
from nexus_core.features import (ANOMALY_CAT_FEATURES, ANOMALY_NUM_FEATURES, DEMAND_CAT, DEMAND_FEATURES,
                                 HANDOVER_FEATURES, HANDOVER_HORIZON_S, anomaly_features, demand_features,
                                 handover_features)
from nexus_core.generator import slice_load_series
from nexus_core.optimizer import evaluate_before_after, optimize_allocation
from nexus_core.schema import SLICE_PROFILES, SLICES, conform, quality_report
from nexus_core.simulator import NetworkSimulator
from nexus_core.topology import load_topology

from ..storage.db import DB, dumps
from .fabric import FabricGateway
from .ledger import make_ledger
from .security import SecurityService
from .architecture import ArchitectureService
from .infra import InfraService
from .integration import IntegrationService
from .models import ModelRegistry

log = logging.getLogger("nexus.hub")
WINDOW_S = 300
RADIO_COLS = ["rsrp_dbm", "sinr_db", "neighbor_gnb_id", "neighbor_rsrp_dbm", "x_m", "y_m", "speed_mps", "cell_load"]


def _now():
    return datetime.now(timezone.utc)


def _clean(v):
    if isinstance(v, (np.floating, float)):
        return None if not np.isfinite(v) else round(float(v), 4)
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, (pd.Timestamp, datetime)):
        return v.isoformat()
    return v


def records(df: pd.DataFrame) -> list[dict]:
    return [{k: _clean(v) for k, v in r.items()} for r in df.to_dict("records")]


class Hub:
    def __init__(self, settings):
        self.s = settings
        self.db = DB(settings.db_path)
        self.ledger = make_ledger(self.db, settings)
        # passerelle Fabric : celle du registre si NEXUS_BLOCKCHAIN_MODE=fabric, sinon une sonde
        # (état + preuve uniquement, aucun ancrage automatique)
        self.fabric = self.ledger.fabric or FabricGateway(self.db, settings)
        self.models = ModelRegistry(settings.artifacts_dir, settings.data_dir)
        # topologie de démonstration (simulateur) et topologie du laboratoire réel (Open5GS/UERANSIM)
        self.topology = load_topology(settings.topology_file)
        self.real_topology = load_topology(settings.real_topology_file) if settings.real_topology_file \
            else load_topology(settings.topology_file)
        self.source = settings.data_source
        self.lock = threading.RLock()
        self.live_cfg = {"n_ue": settings.sim_n_ue, "load_factor": 1.0, "speed_factor": 1.0, "auto_anomalies": True}
        self._new_sim()
        self.window: deque[pd.DataFrame] = deque(maxlen=WINDOW_S)
        self.pending_real: list[dict] = []
        self.pending_events: list[dict] = []
        self.core_stats: dict = {}
        self.last_real_rx: datetime | None = None
        self.latest_pred: dict = {}
        self.alert_cooldown: dict = {}
        self.current_allocation = {s: round(1 / 3, 4) for s in SLICES}
        self.last_snapshot: dict = {}
        self.tick_count = 0
        self.tick_ms = 0.0
        self._csv_cache: dict = {}
        self.last_generated: dict = {}
        self.recent_events: deque = deque(maxlen=200)   # handovers + alertes (Twin, Overview)
        self.prev_gnb: dict = {}
        self.node_overrides: dict = {}                 # états forcés par l'opérateur (maintenance…)
        self.alert_state: dict = {}
        self.flag_hist: dict = {}                    # ue_id -> (instant, risque, type) de la dernière alerte
        # topologie visible immédiatement, avant la première mesure
        self.last_snapshot = self._snapshot(None)
        self.inventory_cache: dict = {}
        self.security = SecurityService(self)
        self.architecture = ArchitectureService(self)
        self.infra = InfraService(self)
        self.integration = IntegrationService(self)

    # ================================================================ sources
    def _new_sim(self):
        c = self.live_cfg
        self.sim = NetworkSimulator(self.topology, n_ue=int(c["n_ue"]), seed=int(time.time()) % 10000,
                                    load_factor=float(c["load_factor"]), speed_factor=float(c["speed_factor"]),
                                    start_time=_now(), scenario_id="live", source="synthetic_demo",
                                    allocation=getattr(self, "current_allocation", None))
        # en live, le temps du simulateur suit l'horloge réelle
        self.sim_t0 = _now()

    def set_source(self, source: str):
        if source not in ("synthetic_demo", "real_5g"):
            raise ValueError("source invalide")
        with self.lock:
            self.source = source
            self.window.clear()
            self.latest_pred.clear()
            self.prev_gnb.clear()
            self.alert_state.clear()
            self.last_real_df = None
            self.last_snapshot = self._snapshot(None)
        self.ledger.record("config_change", {"data_source": source}, "nexus-backend")
        return {"source": source}

    def configure_live(self, **kw):
        with self.lock:
            for k, v in kw.items():
                if v is not None and k in self.live_cfg:
                    self.live_cfg[k] = v
            self._new_sim()
            self.window.clear()
        return self.live_cfg

    def inject_anomaly(self, kind: str, duration: int = 45, n_ue: int = 3):
        with self.lock:
            n = self.sim.n_ue
            ues = list(range(n)) if kind == "upf_overload" else list(np.random.choice(n, min(n_ue, n), replace=False))
            self.sim.anomaly_plan.append({"type": kind, "start": self.sim.t, "duration": duration,
                                          "ues": [int(u) for u in ues]})
        return {"injected": kind, "ues": [self.sim.ue_ids[u] for u in ues], "duration_s": duration,
                "note": "anomalie injectée dans le Digital Twin (mode synthetic_demo)"}

    # ---------------------------------------------------------- ingestion réelle
    def ingest_metrics(self, rows: list[dict]) -> dict:
        ok = [r for r in rows if r.get("ue_id")]
        edge = []
        for r in ok:
            r.setdefault("timestamp", _now().isoformat())
            r["source"] = "real_5g"
            if r.get("edge_rtt_ms") is not None or r.get("central_rtt_ms") is not None:
                edge.append((r["timestamp"], r["ue_id"], r.get("edge_rtt_ms"), r.get("central_rtt_ms")))
        if edge:   # atelier 12 : RTT Edge / central mesurés par le collecteur
            self.db.executemany("INSERT INTO edge_measures (ts, ue_id, edge_rtt_ms, central_rtt_ms) VALUES (?,?,?,?)",
                                edge)
        with self.lock:
            self.pending_real.extend(ok)
            self.last_real_rx = _now()
        return {"accepted": len(ok), "rejected": len(rows) - len(ok)}

    def ingest_core(self, stats: dict):
        with self.lock:
            self.core_stats = {**stats, "received_at": _now().isoformat()}
        return {"ok": True}

    def ingest_events(self, events: list[dict]):
        with self.lock:
            self.pending_events.extend(events)
        for e in events:
            self.security.ingest_real_event(e)
        ids = self.ledger.record_batch([{"event_type": f"real_{e.get('type', 'event')}", "source": "real_5g",
                                         "payload": e} for e in events])
        return {"accepted": len(events), "ledger_event_ids": ids}

    def _real_frame(self) -> pd.DataFrame | None:
        with self.lock:
            rows, self.pending_real = self.pending_real, []
            events, self.pending_events = self.pending_events, []
        if not rows:
            return None
        df = conform(pd.DataFrame(rows), source="real_5g")
        df["scenario_id"] = df["scenario_id"].fillna("real")
        for c in ("gnb_id", "neighbor_gnb_id", "target_gnb_id", "anomaly_type", "slice_type", "ue_id"):
            df[c] = df[c].astype(object)
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce").fillna(pd.Timestamp(_now()))
        # 1) grandeurs radio absentes -> Digital Twin (UE réel i  <->  UE jumeau i)
        snap = self.sim.last["row"] if self.sim.last else self.sim.step()
        ue_ids = sorted(df["ue_id"].astype(str).unique())
        idx = {u: i % self.sim.n_ue for i, u in enumerate(ue_ids)}
        for c in RADIO_COLS:
            twin_vals = np.asarray(snap[c] if c in snap else [np.nan] * self.sim.n_ue)
            fill = df["ue_id"].map(lambda u: twin_vals[idx[str(u)]])
            df[c] = df[c].where(df[c].notna(), fill)
        default_gnb = self.real_topology["gnbs"][0]["id"] if self.real_topology["gnbs"] else "gnb-1"
        df["gnb_id"] = df["gnb_id"].fillna(default_gnb)
        df["radio_estimated"] = 1      # RSRP/SINR estimés par le jumeau : UERANSIM n'a pas de canal radio
        # 2) CPU / mémoire du cœur
        for c in ("cpu_pct", "mem_pct"):
            if self.core_stats.get(c) is not None:
                df[c] = df[c].fillna(self.core_stats[c])
        # 3) slice manquante -> déduite du SST
        sst2slice = {v["sst"]: k for k, v in SLICE_PROFILES.items()}
        df["slice_type"] = df["slice_type"].fillna(df["sst"].map(sst2slice)).fillna("eMBB")
        # 4) handovers observés dans les logs
        df["handover_event"] = df["handover_event"].fillna(0).astype(int)
        for e in events:
            if "handover" in str(e.get("type", "")).lower() and e.get("ue_id"):
                m = df["ue_id"] == e["ue_id"]
                df.loc[m, "handover_event"] = 1
                df.loc[m, "handover_success"] = int(e.get("success", 1))
                df.loc[m, "target_gnb_id"] = e.get("target_gnb_id", "")
        df["is_anomaly"] = df["is_anomaly"].fillna(0)
        df["anomaly_type"] = df["anomaly_type"].fillna("unknown")
        return df

    # ================================================================ boucle
    def tick(self) -> dict:
        t0 = time.perf_counter()
        with self.lock:
            if self.source == "synthetic_demo":
                if self.live_cfg.get("auto_anomalies") and self.sim.t > 60 and np.random.random() < 1 / 150:
                    self.inject_anomaly(str(np.random.choice(["ddos_flood", "latency_spike", "packet_loss_burst",
                                                               "signal_drop", "upf_overload"])),
                                        duration=int(np.random.randint(20, 50)))
                df = pd.DataFrame(self.sim.step())
                df["timestamp"] = pd.Timestamp(_now())
            else:
                self.sim.step()
                df = self._real_frame()
            if df is None or df.empty:
                # réseau réel : le collecteur envoie toutes les ~5 s ; on garde le dernier état connu
                # (marqué « âge de la mesure ») au lieu de vider la topologie entre deux envois
                last = getattr(self, "last_real_df", None)
                if self.source == "real_5g" and last is not None and \
                        (_now() - self.last_real_rx).total_seconds() < 60:
                    snap = self._snapshot(last, None, self.latest_pred, [])
                    snap["measure_age_s"] = round((_now() - self.last_real_rx).total_seconds(), 1)
                    self.last_snapshot = snap
                    return snap
                self.last_snapshot = self._snapshot(None)
                return self.last_snapshot
            if self.source == "real_5g":
                self.last_real_df = df.groupby("ue_id", as_index=False).tail(1)
            self.window.append(df)
        self._store_metrics(df)
        new_alerts = self._detect_anomalies(df)
        preds = self._predict_handover(df)
        ev = []
        for r in df[df["handover_event"] == 1].itertuples():
            ev.append({"event_type": "handover", "source": self.source, "payload": {
                "ue_id": r.ue_id, "serving_after": r.gnb_id, "target": r.target_gnb_id,
                "success": int(r.handover_success or 0), "rsrp_dbm": _clean(r.rsrp_dbm), "latency_ms": _clean(r.latency_ms)}})
        if self.tick_count % 30 == 0:
            w = self.window_df(30)
            digest = {"rows": int(len(w)), "first": str(w["timestamp"].min()), "last": str(w["timestamp"].max()),
                      "latency_mean_ms": _clean(w["latency_ms"].mean()), "throughput_sum_mbps": _clean(w["throughput_mbps"].sum()),
                      "rows_sha256": __import__("hashlib").sha256(w.to_csv(index=False).encode()).hexdigest()}
            ev.append({"event_type": "metrics_digest", "source": self.source, "payload": digest})
        if ev:
            self.ledger.record_batch(ev)
        events = self._track_events(df, new_alerts)
        self.tick_count += 1
        self.tick_ms = round((time.perf_counter() - t0) * 1000, 1)
        self.last_snapshot = self._snapshot(df, new_alerts, preds, events)
        return self.last_snapshot

    def window_df(self, last_s: int | None = None) -> pd.DataFrame:
        with self.lock:
            frames = list(self.window)[-last_s:] if last_s else list(self.window)
        if not frames:
            return pd.DataFrame(columns=["timestamp", "ue_id", "latency_ms", "throughput_mbps", "slice_type"])
        return pd.concat(frames, ignore_index=True)

    def _store_metrics(self, df: pd.DataFrame):
        rows = []
        for r in records(df):
            rows.append((r["timestamp"], r["source"], r.get("ue_id"), r.get("gnb_id"), r.get("slice_type"),
                         r.get("latency_ms"), r.get("jitter_ms"), r.get("throughput_mbps"), r.get("packet_loss_pct"),
                         r.get("cpu_pct"), r.get("mem_pct"), r.get("rsrp_dbm"), r.get("handover_event"), dumps(r)))
        self.db.executemany("INSERT INTO metrics (ts, source, ue_id, gnb_id, slice_type, latency_ms, jitter_ms, "
                            "throughput_mbps, packet_loss_pct, cpu_pct, mem_pct, rsrp_dbm, handover_event, payload) "
                            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
        if self.tick_count % 300 == 0:   # rétention : 200k lignes synthétiques max (les réelles sont gardées)
            self.db.execute("DELETE FROM metrics WHERE source='synthetic_demo' AND id < "
                            "(SELECT MAX(id) FROM metrics) - 200000")
            self.db.execute("DELETE FROM predictions WHERE id < (SELECT MAX(id) FROM predictions) - 100000")

    # ------------------------------------------------------------- IA : A25
    def score_anomalies(self, df: pd.DataFrame) -> pd.DataFrame:
        pipe, meta = self.models.get("anomaly")
        out = anomaly_features(df)
        if pipe is None:
            out["anomaly_score"], out["is_alert"], out["predicted_type"] = np.nan, 0, "model_unavailable"
            return out
        F = ANOMALY_NUM_FEATURES + ANOMALY_CAT_FEATURES
        out["anomaly_score"] = -pipe.decision_function(out[F])
        thr = float(meta.get("threshold", 0.0))
        out["is_alert"] = (out["anomaly_score"] >= thr).astype(int)
        clf, _ = self.models.get("anomaly_classifier")
        out["predicted_type"] = clf.predict(out[F]) if clf is not None else "atypical"
        # IF signale un comportement atypique que le classifieur ne range dans aucune classe connue
        out["predicted_type"] = out["predicted_type"].replace({"none": "atypical"})
        out["threshold"] = thr
        return out

    def _risk(self, score, thr, ptype):
        if ptype in ("ddos_flood", "upf_overload") or score >= thr + 0.12:
            return "critical"
        return "warning"

    def _detect_anomalies(self, df):
        """Alerte seulement si le score dépasse le seuil sur au moins 2 des 3 dernières mesures de l'UE
        (lissage temporel : supprime la plupart des faux positifs isolés)."""
        sc = self.score_anomalies(df)
        for r in sc.itertuples():
            h = self.flag_hist.setdefault(r.ue_id, deque(maxlen=3))
            h.append(int(r.is_alert))
        sc = sc[(sc["is_alert"] == 1) & sc["ue_id"].map(lambda u: sum(self.flag_hist[u]) >= 2)]
        now = _now()
        created = []
        for r in sc.itertuples():
            key = (r.ue_id, str(r.predicted_type))
            if key in self.alert_cooldown and now - self.alert_cooldown[key] < timedelta(seconds=20):
                continue
            self.alert_cooldown[key] = now
            m = {k: _clean(getattr(r, k)) for k in ("latency_ms", "jitter_ms", "packet_loss_pct", "throughput_mbps",
                                                    "cpu_pct", "mem_pct", "latency_ratio", "throughput_ratio")}
            risk = self._risk(r.anomaly_score, r.threshold, str(r.predicted_type))
            payload = {"ue_id": r.ue_id, "slice_type": r.slice_type, "score": _clean(r.anomaly_score),
                       "threshold": _clean(r.threshold), "predicted_type": str(r.predicted_type), "risk": risk, **m}
            eid = self.ledger.record("anomaly_alert", payload, self.source)
            cur = self.db.execute(
                "INSERT INTO alerts (ts, source, ue_id, slice_type, gnb_id, score, threshold, risk, predicted_type, "
                "metrics, status, ledger_event_id) VALUES (?,?,?,?,?,?,?,?,?,?, 'New', ?)",
                (now.isoformat(), self.source, r.ue_id, r.slice_type, r.gnb_id, _clean(r.anomaly_score),
                 _clean(r.threshold), risk, str(r.predicted_type), dumps(m), eid))
            created.append({"id": cur.lastrowid, "ts": now.isoformat(), **payload})
        return created

    # ------------------------------------------------------------- IA : A24
    def _predict_handover(self, df):
        pipe, meta = self.models.get("handover")
        if pipe is None:
            return {}
        w = self.window_df(8)
        f = handover_features(w, with_target=False)
        last = f.groupby("ue_id").tail(1)
        p = pipe.predict_proba(last[HANDOVER_FEATURES])[:, 1]
        thr = float(meta.get("threshold", 0.5))
        now = _now()
        out, rows = {}, []
        for (r, prob) in zip(last.itertuples(), p):
            out[r.ue_id] = {"ue_id": r.ue_id, "gnb_id": r.gnb_id, "neighbor_gnb_id": r.neighbor_gnb_id,
                            "probability": round(float(prob), 4), "decision": int(prob >= thr),
                            "rsrp_dbm": _clean(r.rsrp_dbm), "neighbor_rsrp_dbm": _clean(r.neighbor_rsrp_dbm),
                            "speed_mps": _clean(r.speed_mps), "slice_type": r.slice_type}
            rows.append((now.isoformat(), self.source, r.ue_id, r.gnb_id, r.neighbor_gnb_id, float(prob), int(prob >= thr), 0))
        self.db.executemany("INSERT INTO predictions (ts, source, ue_id, gnb_id, neighbor_gnb_id, probability, "
                            "decision, observed) VALUES (?,?,?,?,?,?,?,?)", rows)
        # vérité terrain : un handover observé maintenant valide les prédictions des 5 s précédentes
        since = (now - timedelta(seconds=HANDOVER_HORIZON_S)).isoformat()
        for u in df.loc[df["handover_event"] == 1, "ue_id"]:
            self.db.execute("UPDATE predictions SET observed=1 WHERE ue_id=? AND ts>=?", (u, since))
        self.latest_pred = out
        return out

    # ================================================================ vues
    # ================================================================ topologie / événements
    @property
    def display_topology(self) -> dict:
        return self.real_topology if self.source == "real_5g" else self.topology

    def _track_events(self, df, alerts) -> list[dict]:
        """Handovers (gNB source -> cible) et alertes de ce tick."""
        ts = _now().isoformat()
        evs = []
        for r in df.itertuples():
            prev, cur = self.prev_gnb.get(r.ue_id), r.gnb_id
            changed = bool(prev and cur and prev != cur)
            ho = int(r.handover_event or 0) == 1
            if changed:
                evs.append({"ts": ts, "type": "handover", "ue_id": r.ue_id, "slice": r.slice_type,
                            "from": prev, "to": cur, "success": 1})
            elif ho:   # tentative A3 échouée : l'UE reste sur sa cellule
                tgt = getattr(r, "target_gnb_id", None)
                evs.append({"ts": ts, "type": "handover", "ue_id": r.ue_id, "slice": r.slice_type,
                            "from": cur, "to": tgt if isinstance(tgt, str) and tgt else None, "success": 0})
            self.prev_gnb[r.ue_id] = cur
        now = _now()
        for a in alerts or []:
            self.alert_state[a["ue_id"]] = (now, a["risk"], a["predicted_type"])
            evs.append({"ts": ts, "type": "alert", "ue_id": a["ue_id"], "slice": a.get("slice_type"),
                        "risk": a["risk"], "kind": a["predicted_type"], "alert_id": a.get("id")})
        self.recent_events.extend(evs)
        return evs

    def _ensure_gnbs(self, ids):
        """Mode réel : un gNB vu dans les mesures mais absent du fichier de topologie est ajouté."""
        topo = self.display_topology
        known = {g["id"] for g in topo["gnbs"]}
        for gid in sorted(set(i for i in ids if isinstance(i, str) and i) - known):
            n = len(topo["gnbs"])
            topo["gnbs"].append({"id": gid, "label": gid, "position": [650.0 * (n % 2), 560.0 * (n // 2)],
                                 "tx_power_dbm": 43.0, "capacity_mbps": 400.0, "host": "découvert", "discovered": True})

    @staticmethod
    def _ring_layout(ues, gpos):
        """Mode réel : UERANSIM ne fournit pas de position. Disposition schématique déterministe
        des UE autour de leur gNB serveur (aucune valeur inventée : c'est une mise en page)."""
        by = {}
        for u in sorted(ues, key=lambda x: x["id"]):
            by.setdefault(u["gnb"], []).append(u)
        for g, lst in by.items():
            cx, cy = gpos.get(g, (325.0, 275.0))
            n = len(lst)
            for k, u in enumerate(lst):
                a = 2 * np.pi * k / max(n, 1) + 0.6
                r = 150.0 + 40.0 * (k % 2)
                u["x"], u["y"] = round(float(cx + r * np.cos(a)), 1), round(float(cy + r * np.sin(a)), 1)
                u["position_kind"] = "schematic"

    def _snapshot(self, df, alerts=None, preds=None, events=None):
        real = self.source == "real_5g"
        if real and df is not None:
            self._ensure_gnbs(df["gnb_id"].unique())
        topo = self.display_topology
        base = {"t": self.tick_count, "timestamp": _now().isoformat(), "source": self.source,
                "mode": "real" if real else "demo",
                "topology_label": topo.get("name", "Réseau"), "area": topo.get("area"),
                "tick_ms": self.tick_ms, "new_alerts": alerts or [], "events": events or [],
                "waiting_for_collector": real and df is None,
                "core": {**topo["core"], "state": "normal"}}
        cap = {g["id"]: g["capacity_mbps"] for g in topo["gnbs"]}
        gpos = {g["id"]: tuple(g["position"]) for g in topo["gnbs"]}
        ues, gnbs = [], []
        now = _now()
        if df is not None:
            df = df.groupby("ue_id", as_index=False, sort=False).tail(1)   # un nœud par UE
            for r in records(df):
                al = self.alert_state.get(r["ue_id"])
                live_alert = al if al and (now - al[0]).total_seconds() < 15 else None
                pr = (preds or {}).get(r["ue_id"], {})
                ues.append({"id": r["ue_id"], "slice": r.get("slice_type"), "gnb": r.get("gnb_id"),
                            "x": r.get("x_m"), "y": r.get("y_m"), "speed": r.get("speed_mps"),
                            "rsrp": r.get("rsrp_dbm"), "sinr": r.get("sinr_db"), "latency": r.get("latency_ms"),
                            "jitter": r.get("jitter_ms"), "throughput": r.get("throughput_mbps"),
                            "loss": r.get("packet_loss_pct"), "handover": r.get("handover_event"),
                            "injected": None if real else (r.get("anomaly_type") if r.get("anomaly_type") != "none" else None),
                            "alert": live_alert[1] if live_alert else None,
                            "alert_kind": live_alert[2] if live_alert else None,
                            "ho_prob": pr.get("probability"), "ho_target": pr.get("neighbor_gnb_id"),
                            "ho_decision": pr.get("decision"),
                            "position_kind": "simulated", "radio_kind": "estimated" if real else "simulated"})
            if real:
                self._ring_layout(ues, gpos)
            base["cpu_pct"] = _clean(df["cpu_pct"].mean())
            base["mem_pct"] = _clean(df["mem_pct"].mean())
        if self.core_stats.get("cpu_pct") is not None and real:
            base["cpu_pct"] = self.core_stats.get("cpu_pct")
        for g in topo["gnbs"]:
            m = [u for u in ues if u["gnb"] == g["id"]]
            thr = sum((u["throughput"] or 0) for u in m)
            load = thr / cap[g["id"]]
            st = "normal"
            if load > 0.85 or any((u["latency"] or 0) > 150 for u in m):
                st = "congestion"
            if any(u["alert"] for u in m):
                st = "anomaly"
            st = self.node_overrides.get(g["id"], st)
            gnbs.append({"id": g["id"], "label": g.get("label", g["id"]), "x": g["position"][0], "y": g["position"][1],
                         "host": g.get("host"), "ip": g.get("ip"), "load": round(load, 4), "n_ue": len(m),
                         "throughput": round(thr, 2), "capacity_mbps": cap[g["id"]], "state": st,
                         "state_override": self.node_overrides.get(g["id"]),
                         "slices": {s: sum(1 for u in m if u["slice"] == s) for s in SLICES},
                         "avg_latency": round(float(np.mean([u["latency"] or 0 for u in m])), 2) if m else None})
        if (base.get("cpu_pct") or 0) > 90:
            base["core"]["state"] = "congestion"
        lat = [u["latency"] for u in ues if u["latency"] is not None]
        base["kpis"] = {"active_ue": len(ues), "latency_ms": round(float(np.mean(lat)), 2) if lat else None,
                        "throughput_mbps": round(sum((u["throughput"] or 0) for u in ues), 2) if ues else None,
                        "alerts_live": sum(1 for u in ues if u["alert"])}
        base["ues"], base["gnbs"] = ues, gnbs
        return base

    def links(self) -> list[dict]:
        snap = self.last_snapshot or {}
        core = snap.get("core", {}).get("id", "core-5gc")
        out = [{"id": f"bh-{g['id']}", "kind": "backhaul", "from": g["id"], "to": core,
                "load": g.get("load"), "capacity_mbps": g.get("capacity_mbps")} for g in snap.get("gnbs", [])]
        out += [{"id": f"ac-{u['id']}", "kind": "access", "from": u["id"], "to": u["gnb"], "slice": u["slice"],
                 "throughput": u["throughput"], "latency": u["latency"], "rsrp": u["rsrp"]} for u in snap.get("ues", [])]
        return out

    def topology_graph(self) -> dict:
        snap = self.last_snapshot or self._snapshot(None)
        topo = self.display_topology
        return {"mode": snap.get("mode"), "source": self.source, "name": topo.get("name"),
                "label": "Réseau réel Open5GS / UERANSIM" if self.source == "real_5g"
                else "Démonstration — topologie simulée",
                "frequency_ghz": topo.get("frequency_ghz"), "area": topo.get("area"),
                "core": snap.get("core"), "gnbs": snap.get("gnbs", []), "ues": snap.get("ues", []),
                "links": self.links(), "slices": topo.get("slices", []), "updated_at": snap.get("timestamp")}

    def set_node_state(self, node_id: str, state: str | None):
        if node_id not in {g["id"] for g in self.display_topology["gnbs"]}:
            raise KeyError(node_id)
        with self.lock:
            if state in (None, "", "auto"):
                self.node_overrides.pop(node_id, None)
            else:
                self.node_overrides[node_id] = state
        self.ledger.record("config_change", {"node": node_id, "state_override": state}, "web-ui")
        return {"node": node_id, "state_override": self.node_overrides.get(node_id)}

    def overview(self):
        w = self.window_df(60)
        slices = {}
        if len(w):
            for s, g in w.groupby("slice_type"):
                tgt = SLICE_PROFILES.get(s, {}).get("target_latency_ms", 20)
                slices[s] = {"n_ue": int(g["ue_id"].nunique()), "latency_ms": _clean(g["latency_ms"].mean()),
                             "latency_p95_ms": _clean(g["latency_ms"].quantile(.95)),
                             "throughput_mbps": _clean(g.groupby("timestamp")["throughput_mbps"].sum().mean()),
                             "packet_loss_pct": _clean(g["packet_loss_pct"].mean()),
                             "sla_ok_pct": _clean((g["latency_ms"] <= tgt).mean() * 100), "target_latency_ms": tgt}
        series = []
        w5 = self.window_df(120)
        if len(w5):
            ts = w5.groupby("timestamp").agg(latency_ms=("latency_ms", "mean"), throughput_mbps=("throughput_mbps", "sum"),
                                              loss=("packet_loss_pct", "mean"), cpu=("cpu_pct", "mean"))
            series = [{"t": k.isoformat(), **{c: _clean(v) for c, v in row.items()}} for k, row in ts.iterrows()]
        open_alerts = self.db.one("SELECT COUNT(*) c FROM alerts WHERE status!='Resolved'")["c"]
        crit = self.db.one("SELECT COUNT(*) c FROM alerts WHERE status!='Resolved' AND risk='critical'")["c"]
        return {"source": self.source, "active_ue": int(w["ue_id"].nunique()) if len(w) else 0,
                "n_gnb": len(self.display_topology["gnbs"]),
                "latency_ms": _clean(w["latency_ms"].mean()) if len(w) else None,
                "throughput_mbps": _clean(w.groupby("timestamp")["throughput_mbps"].sum().mean()) if len(w) else None,
                "packet_loss_pct": _clean(w["packet_loss_pct"].mean()) if len(w) else None,
                "handovers_5min": int(self.window_df(300)["handover_event"].sum()) if len(w) else 0,
                "open_alerts": open_alerts, "critical_alerts": crit, "slices": slices, "series": series,
                "models": {k: v["loaded"] for k, v in self.models.info()["models"].items()},
                "models_status": self.models.status, "blockchain": {"mode": self.ledger.mode,
                                                                     "n_events": self.ledger.status()["n_events"]},
                "allocation": self.current_allocation, "tick_ms": self.tick_ms,
                "last_real_rx": self.last_real_rx.isoformat() if self.last_real_rx else None,
                "core_stats": self.core_stats}

    # ============================================================ datasets (A14)
    def _csv(self, name):
        p = self.s.data_dir / "synthetic" / name
        if not p.exists():
            from nexus_core.generator import generate
            generate(str(self.s.data_dir / "synthetic"))
        key = (str(p), p.stat().st_mtime)
        if key not in self._csv_cache:
            df = pd.read_csv(p)
            df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
            self._csv_cache = {key: df}
        return self._csv_cache[key]

    def dataset(self, source: str, limit: int | None = None) -> pd.DataFrame:
        if source == "synthetic_demo":
            return self._csv("synthetic_network_metrics.csv")
        if source == "real_5g":
            q = "SELECT payload FROM metrics WHERE source='real_5g' ORDER BY id DESC"
            rows = self.db.query(q + (f" LIMIT {int(limit)}" if limit else ""))
            df = pd.DataFrame([json.loads(r["payload"]) for r in rows])
            if len(df):
                df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
            return df
        if source == "kaggle_public":
            files = sorted((self.s.data_dir / "processed").glob("*.csv"))
            if not files:
                return pd.DataFrame()
            df = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
            df["timestamp"] = pd.to_datetime(df.get("timestamp"), utc=True, errors="coerce")
            return df
        if source == "generated_ai":
            return pd.DataFrame(self.last_generated.get("metrics", []))
        raise ValueError(source)

    def datasets_list(self):
        out = []
        for src in ("synthetic_demo", "kaggle_public", "real_5g", "generated_ai"):
            try:
                n = len(self.dataset(src)) if src != "real_5g" else \
                    self.db.one("SELECT COUNT(*) c FROM metrics WHERE source='real_5g'")["c"]
            except Exception:
                n = 0
            out.append({"source": src, "rows": n, "available": n > 0})
        man = self.s.data_dir / "synthetic" / "generation_manifest.json"
        return {"datasets": out, "synthetic_manifest": json.loads(man.read_text()) if man.exists() else None}

    def quality(self, source):
        df = self.dataset(source)
        if df.empty:
            return {"source": source, "n_rows": 0}
        rep = quality_report(conform(df))
        rep["source"] = source
        return rep

    def records_page(self, source, page=1, page_size=50, ue_id=None, slice_type=None, start=None, end=None):
        df = self.dataset(source)
        if df.empty:
            return {"total": 0, "rows": []}
        if ue_id:
            df = df[df["ue_id"] == ue_id]
        if slice_type:
            df = df[df["slice_type"] == slice_type]
        if start:
            df = df[df["timestamp"] >= pd.Timestamp(start, tz="UTC")]
        if end:
            df = df[df["timestamp"] <= pd.Timestamp(end, tz="UTC")]
        total = len(df)
        page_df = df.iloc[(page - 1) * page_size: page * page_size]
        return {"total": total, "page": page, "page_size": page_size, "rows": records(page_df),
                "ue_ids": sorted(map(str, self.dataset(source)["ue_id"].dropna().unique()))[:500]}

    def timeseries(self, source, freq="1min", ue_id=None, slice_type=None):
        df = self.dataset(source)
        if df.empty:
            return []
        if ue_id:
            df = df[df["ue_id"] == ue_id]
        if slice_type:
            df = df[df["slice_type"] == slice_type]
        g = df.groupby(pd.Grouper(key="timestamp", freq=freq)).agg(
            latency_ms=("latency_ms", "mean"), jitter_ms=("jitter_ms", "mean"),
            throughput_mbps=("throughput_mbps", "mean"), packet_loss_pct=("packet_loss_pct", "mean")).dropna()
        return [{"t": k.isoformat(), **{c: _clean(v) for c, v in r.items()}} for k, r in g.iterrows()][-500:]

    # ============================================================ A26
    def live_slice_demand(self):
        w = self.window_df()
        if len(w) < 10:
            return None, None
        sl = slice_load_series(w)
        cur = sl.sort_values("timestamp").groupby("slice_type").tail(1).set_index("slice_type")["demand_mbps"].to_dict()
        pipe, _ = self.models.get("demand")
        pred = dict(cur)
        if pipe is not None:
            f = demand_features(sl, with_target=False).dropna(subset=["lag6"])
            if len(f):
                last = f.sort_values("timestamp").groupby("slice_type").tail(1)
                p = np.clip(pipe.predict(last[DEMAND_FEATURES + DEMAND_CAT]), 0, None)
                pred.update(dict(zip(last["slice_type"], map(float, p))))
        return cur, pred

    def recommend(self, capacity=None, demand=None):
        cur, pred = self.live_slice_demand()
        demand = demand or pred or {"eMBB": 600, "URLLC": 60, "mMTC": 5}
        rec = optimize_allocation(demand, capacity or self.s.capacity_mbps)
        rec["current_demand_mbps"] = cur
        rec["current_allocation_share"] = self.current_allocation
        rec["current_allocation_mbps"] = {s: round(self.current_allocation[s] * (capacity or self.s.capacity_mbps), 2)
                                          for s in SLICES}
        rec["demand_source"] = "modèle A26 (prédiction t+30s)" if pred else "valeurs par défaut (fenêtre trop courte)"
        self.db.execute("INSERT INTO optimization_actions (ts, kind, allocation, result, applied) VALUES (?,?,?,?,0)",
                        (_now().isoformat(), "recommendation", dumps(rec["allocation_share"]), dumps(rec)))
        return rec

    def simulate_optimization(self, after_share, before_share=None, steps=180):
        before = before_share or self.current_allocation
        return evaluate_before_after(before, after_share, n_ue=self.sim.n_ue, steps=steps,
                                     load_factor=max(1.0, float(self.live_cfg["load_factor"])) * 1.3,
                                     topology=self.topology)

    def apply_allocation(self, share: dict, operator: str = "web-ui"):
        payload = {"allocation_share": share, "capacity_mbps": self.s.capacity_mbps,
                   "slices": [{"slice_type": s, "sst": SLICE_PROFILES[s]["sst"], "sd": SLICE_PROFILES[s]["sd"],
                               "share": share[s]} for s in SLICES], "requested_by": operator}
        applied_real, msg = False, ""
        if self.s.apply_api_url:
            try:
                req = urllib.request.Request(self.s.apply_api_url, data=json.dumps(payload).encode(),
                                             headers={"Content-Type": "application/json",
                                                      "Authorization": f"Bearer {self.s.apply_api_token}"}, method="POST")
                with urllib.request.urlopen(req, timeout=10) as r:
                    applied_real = 200 <= r.status < 300
                    msg = f"API équipe B/A : HTTP {r.status}"
            except Exception as e:
                msg = f"échec API équipe B/A : {e}"
        else:
            msg = "Aucune API autorisée configurée (NEXUS_APPLY_API_URL) : appliqué au Digital Twin uniquement."
        with self.lock:
            self.current_allocation = {s: float(share[s]) for s in SLICES}
            self.sim.allocation = self.current_allocation
        eid = self.ledger.record("optimization_applied", {**payload, "applied_to_real_network": applied_real,
                                                          "message": msg}, self.source)
        self.db.execute("INSERT INTO optimization_actions (ts, kind, allocation, result, applied, ledger_event_id) "
                        "VALUES (?,?,?,?,?,?)", (_now().isoformat(), "apply", dumps(share), msg, int(applied_real), eid))
        return {"applied_to_real_network": applied_real, "simulated_only": not applied_real, "message": msg,
                "ledger_event_id": eid, "allocation": self.current_allocation}

    # ============================================================ modèles sur réel
    def evaluate_real(self):
        real = self.dataset("real_5g", limit=50000)
        if real.empty:
            return {"error": "Aucune métrique real_5g reçue. Lancer le collecteur sur la VM."}
        train = self._csv("synthetic_network_metrics.csv").sample(30000, random_state=0)
        out = {"n_real_rows": int(len(real))}
        hp, hm = self.models.get("handover")
        ap, am = self.models.get("anomaly")
        if hp is not None:
            out["handover"] = evaluate_handover_on_real(hp, hm, real, train)
        if ap is not None:
            out["anomaly"] = evaluate_anomaly_on_real(ap, am, real, train)
        self.ledger.record("model_evaluation_real", {"n_rows": out["n_real_rows"],
                                                     "anomaly_alert_rate": out.get("anomaly", {}).get("alert_rate")},
                           "nexus-backend")
        return out

    def recalibrate(self, minutes: int = 10, target_alert_rate: float = 0.02):
        real = self.dataset("real_5g", limit=50000)
        if real.empty:
            return {"error": "pas de données réelles"}
        real = real[real["timestamp"] >= real["timestamp"].max() - pd.Timedelta(minutes=minutes)]
        if len(real) < 100:
            return {"error": f"seulement {len(real)} lignes réelles sur {minutes} min : il en faut au moins 100"}
        pipe, meta = self.models.get("anomaly")
        old = meta.get("threshold")
        thr = recalibrate_threshold(pipe, real, target_alert_rate)
        meta["threshold"] = thr
        meta["recalibrated_on"] = {"source": "real_5g", "minutes": minutes, "rows": int(len(real)),
                                   "at": _now().isoformat(), "previous_threshold": old}
        (self.s.artifacts_dir / "anomaly_pipeline.metadata.json").write_text(json.dumps(meta, indent=2, default=str))
        return {"old_threshold": old, "new_threshold": thr, "rows_used": int(len(real))}
