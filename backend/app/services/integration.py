"""Atelier 28 — Integration Lab : un scénario de bout en bout en 15 étapes.

Chaque étape indique sa SOURCE :
  « réel »    : constaté sur le laboratoire (collecteur, logs, registre) ;
  « jumeau »  : jumeau numérique en mode démonstration ;
  « simulé »  : laboratoire de sécurité isolé (atelier 27) ;
L'étape 12 attend la confirmation de l'opérateur : rien n'est appliqué sans elle.
"""
from __future__ import annotations

import json
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone

from ..storage.db import dumps

STEPS = [
    ("connect", "Un UE se connecte"), ("auth", "Le réseau l'authentifie"), ("pdu", "Session PDU établie"),
    ("slice", "Slice attribuée"), ("traffic", "Trafic généré"), ("metrics", "Métriques collectées"),
    ("ai", "L'IA analyse les performances"), ("handover", "Handover prédit"),
    ("inject", "Anomalie injectée (environnement contrôlé)"), ("detect", "L'IA détecte l'anomalie"),
    ("propose", "Règle de protection proposée"), ("confirm", "L'opérateur confirme"),
    ("compare", "Avant / après comparés"), ("ledger", "Événement enregistré dans la blockchain"),
    ("verify", "Intégrité vérifiée"),
]


def _now():
    return datetime.now(timezone.utc)


class IntegrationService:
    def __init__(self, hub):
        self.hub = hub
        self.runs: dict[str, dict] = {}

    def start(self, scenario: str = "dos", pace_s: float = 0.7) -> dict:
        rid = f"int-{uuid.uuid4().hex[:8]}"
        run = {"run_id": rid, "started": _now().isoformat(), "mode": self.hub.source, "scenario": scenario,
               "status": "running", "current": 0,
               "steps": [{"n": i + 1, "key": k, "title": t, "status": "pending", "source": None, "evidence": None,
                          "data": {}, "links": []} for i, (k, t) in enumerate(STEPS)]}
        self.runs[rid] = run
        run["_confirm"] = threading.Event()
        threading.Thread(target=self._run, args=(run, pace_s), daemon=True).start()
        return self.public(run)

    @staticmethod
    def public(run):
        return {k: v for k, v in run.items() if not k.startswith("_")}

    def get(self, rid):
        r = self.runs.get(rid)
        if r:
            return self.public(r)
        row = self.hub.db.one("SELECT * FROM integration_runs WHERE run_id=?", (rid,))
        return json.loads(row["steps"]) if row else None

    def latest(self):
        if self.runs:
            return self.public(list(self.runs.values())[-1])
        row = self.hub.db.one("SELECT * FROM integration_runs ORDER BY ts DESC LIMIT 1")
        return json.loads(row["steps"]) if row else None

    def confirm(self, rid, accept=True):
        r = self.runs.get(rid)
        if not r or r["status"] != "waiting_operator":
            return {"ok": False, "error": "aucune confirmation attendue"}
        r["_accept"] = accept
        r["_confirm"].set()
        return {"ok": True}

    # ----------------------------------------------------------------- étapes
    def _set(self, run, key, status, source=None, evidence=None, data=None, links=None):
        s = next(x for x in run["steps"] if x["key"] == key)
        s.update({"status": status})
        if source:
            s["source"] = source
        if evidence:
            s["evidence"] = evidence
        if data:
            s["data"] = data
        if links:
            s["links"] = links
        run["current"] = s["n"]

    def _run(self, run, pace):
        hub, real = self.hub, self.hub.source == "real_5g"
        try:
            def step(key):
                self._set(run, key, "running")
                time.sleep(pace)

            # 1–4 : attachement, authentification, session, slice ------------------------------
            snap = hub.last_snapshot or {}
            ues = snap.get("ues") or []
            pred = hub.latest_pred or {}
            ue = max(ues, key=lambda u: (u.get("ho_prob") or 0)) if ues else None
            step("connect")
            if real:
                ev = hub.db.one("SELECT ts FROM ledger_events WHERE event_type='real_registration_success' "
                                "ORDER BY ts DESC LIMIT 1")
                self._set(run, "connect", "done" if ue else "warning", "réel",
                          f"{ue['id']} mesuré par le collecteur" if ue else "aucun UE mesuré : lancer le collecteur",
                          {"registration_log": ev["ts"] if ev else None},
                          [{"label": "Architecture", "to": f"/architecture?flow=registration&select={ue['id'] if ue else ''}"}])
            else:
                self._set(run, "connect", "done", "jumeau", f"{ue['id']} attaché à {ue['gnb']}" if ue else "—",
                          {"ue": ue and ue["id"], "gnb": ue and ue["gnb"]},
                          [{"label": "Voir dans le jumeau", "to": f"/twin?select={ue['id']}" if ue else "/twin"}])
            step("auth")
            fails = hub.db.one("SELECT COUNT(*) n FROM security_logs WHERE origin='real' AND ts >= ?",
                               ((_now() - timedelta(minutes=10)).isoformat(),))["n"]
            self._set(run, "auth", "done", "réel" if real else "jumeau",
                      ("5G-AKA réussie (aucun rejet récent)" if not fails else f"{fails} rejets récents dans les logs")
                      if real else "procédure 5G-AKA illustrée (AMF → AUSF → UDM)",
                      {"auth_failures_10min": fails},
                      [{"label": "Procédure 5G-AKA", "to": "/architecture?flow=authentication"}])
            step("pdu")
            pdu = hub.db.one("SELECT ts FROM ledger_events WHERE event_type='real_pdu_session_established' "
                             "ORDER BY ts DESC LIMIT 1")
            self._set(run, "pdu", "done" if (pdu or not real) else "warning", "réel" if real else "jumeau",
                      (f"session observée dans les logs ({pdu['ts'][11:19]})" if pdu else "aucune session dans les logs")
                      if real else "session établie par le SMF du jumeau",
                      links=[{"label": "Procédure", "to": "/architecture?flow=session"}])
            step("slice")
            self._set(run, "slice", "done", "réel" if real else "jumeau",
                      f"{ue['slice']} (SST {({'eMBB': 1, 'URLLC': 2, 'mMTC': 3}).get(ue['slice'], '?')})" if ue else "—",
                      {"slice": ue and ue["slice"]}, [{"label": "Sélection de slice", "to": "/architecture?flow=slicing"}])

            # 5–8 : trafic, métriques, IA, handover --------------------------------------------
            step("traffic")
            self._set(run, "traffic", "done", "réel" if real else "jumeau",
                      f"{ue['throughput']:.1f} Mbit/s, {ue['latency']:.1f} ms" if ue else "—",
                      {"throughput_mbps": ue and ue["throughput"], "latency_ms": ue and ue["latency"]})
            step("metrics")
            n = hub.db.one("SELECT COUNT(*) n FROM metrics WHERE ts >= ? AND source=?",
                           ((_now() - timedelta(minutes=2)).isoformat(), hub.source))["n"]
            self._set(run, "metrics", "done" if n else "warning", "réel" if real else "jumeau",
                      f"{n} mesures enregistrées sur 2 min", {"n": n}, [{"label": "Données", "to": "/data"}])
            step("ai")
            alert = ue and ue.get("alert")
            self._set(run, "ai", "done", "réel" if real else "jumeau",
                      f"{ue['id']} : {'comportement atypique' if alert else 'comportement normal'}" if ue else "—",
                      links=[{"label": "Anomalies", "to": "/anomalies"}])
            step("handover")
            hp = ue and (ue.get("ho_prob") or 0)
            self._set(run, "handover", "done", "réel" if real else "jumeau",
                      f"{ue['id']} : {hp:.0%} vers {ue.get('ho_target') or '—'}" if ue else "—",
                      {"probability": hp, "target": ue and ue.get("ho_target")},
                      [{"label": "Handover", "to": f"/handover?ue={ue['id']}" if ue else "/handover"}])

            # 9–11 : attaque contrôlée, détection, proposition (laboratoire simulé) -------------
            step("inject")
            lab = hub.security.start_run(run["scenario"], mirror_live=not real)
            self._set(run, "inject", "done", "simulé",
                      f"{lab['info']['title']} dans le laboratoire isolé"
                      + (" + injection dans le jumeau" if lab.get("mirrored_live") else ""),
                      {"lab_run_id": lab["run_id"]}, [{"label": "Security Center", "to": "/security"}])
            step("detect")
            dets = [d for d in lab["detections"] if d["phase"] == "attack"]
            cats = sorted({lab["categories"][d["category"]] for d in dets})
            delay = (lab["detection"]["detection_t"] - lab["phases"]["attack"][0]) if lab["detection"]["detected"] else None
            self._set(run, "detect", "done" if dets else "warning", "simulé",
                      (f"{', '.join(cats)} en {delay} s (suspicion, non confirmée)" if dets else "non détecté"),
                      {"categories": cats, "delay_s": delay},
                      [{"label": "Preuve", "to": f"/blockchain?event={lab['alert_ledger_event_id']}"}]
                      if lab.get("alert_ledger_event_id") else None)
            step("propose")
            self._set(run, "propose", "done", "simulé", " ; ".join(p["title"] for p in lab["proposals"]),
                      {"proposals": lab["proposals"]})

            # 12 : confirmation de l'opérateur -------------------------------------------------
            self._set(run, "confirm", "waiting_operator", "opérateur", "en attente de votre décision")
            run["status"] = "waiting_operator"
            run["_confirm"].wait(timeout=600)
            run["status"] = "running"
            accept = run.get("_accept", False)
            self._set(run, "confirm", "done" if accept else "warning", "opérateur",
                      "mitigation confirmée (réversible)" if accept else "mitigation refusée ou délai dépassé")
            time.sleep(pace)

            # 13–15 : avant/après, registre, vérification --------------------------------------
            step("compare")
            m = hub.security.mitigate(lab["run_id"], list(range(len(lab["proposals"]))) if accept else [],
                                      operator="integration-lab")
            c = m.get("comparison", {})
            b, a = c.get("before") or {}, c.get("after") or {}
            self._set(run, "compare", "done" if m.get("ok") else "failed", "simulé",
                      f"latence {b.get('latency_ms')} → {a.get('latency_ms')} ms, pertes {b.get('loss_pct')} → "
                      f"{a.get('loss_pct')} %" if b else "—", {"comparison": c})
            step("ledger")
            eid = m.get("ledger_event_id")
            fab = hub.db.one("SELECT status FROM fabric_anchors WHERE event_id=?", (eid,)) if eid else None
            self._set(run, "ledger", "done" if eid else "failed", "réel",
                      f"bloc local + {'ancrage Fabric : ' + fab['status'] if fab else 'Fabric non activé (registre local)'}",
                      {"event_id": eid}, [{"label": "Blockchain", "to": f"/blockchain?event={eid}"}] if eid else None)
            step("verify")
            v = hub.ledger.verify(eid) if eid else {"verdict": "—"}
            self._set(run, "verify", "done" if v.get("verdict") == "INTÈGRE" else "warning", "réel",
                      v.get("verdict"), {"verdict": v.get("verdict")},
                      [{"label": "Vérifier", "to": f"/blockchain?event={eid}"}] if eid else None)
            run["status"] = "done"
        except Exception as e:   # l'étape en cours passe en échec, le reste est conservé
            cur = next((s for s in run["steps"] if s["status"] == "running"), None)
            if cur:
                cur.update({"status": "failed", "evidence": str(e)[:200]})
            run["status"] = "failed"
        finally:
            run["finished"] = _now().isoformat()
            self.hub.db.execute("INSERT OR REPLACE INTO integration_runs VALUES (?,?,?,?)",
                                (run["run_id"], run["started"], run["mode"], dumps(self.public(run))))
