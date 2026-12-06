"""Atelier 27 — Security Center : règles (firewall, ACL), laboratoire, journaux, mitigations.

Principes :
  * les règles sont versionnées ; toute modification crée une version et peut être annulée ;
  * le laboratoire est une SIMULATION isolée (nexus_core/security_lab.py), étiquetée comme telle ;
  * sur le réseau réel, le backend n'applique rien : il exporte un script nftables à relire ;
  * chaque alerte importante, mitigation ou retour arrière est enregistré dans la blockchain (atelier 21).
"""
from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timedelta, timezone

import pandas as pd

from nexus_core.security_lab import (CATEGORIES, SCENARIOS, LabRun, apply_proposals, base_ruleset, categorize,
                                     evaluate, mask_imsi, to_nftables, validate_rule)
from nexus_core.features import ANOMALY_CAT_FEATURES, ANOMALY_NUM_FEATURES

from ..storage.db import dumps


def _now():
    return datetime.now(timezone.utc)


class SecurityService:
    RUN_TTL_S = 1800

    def __init__(self, hub):
        self.hub = hub
        self.db = hub.db
        self.runs: dict[str, tuple[float, LabRun, dict]] = {}
        if not self.db.one("SELECT version FROM security_rulesets LIMIT 1"):
            self.db.execute("INSERT INTO security_rulesets VALUES (1, ?, 'système', 'configuration de base', ?, 1)",
                            (_now().isoformat(), dumps(base_ruleset())))

    # ================================================================ règles
    def active(self) -> dict:
        r = self.db.one("SELECT * FROM security_rulesets WHERE active=1 ORDER BY version DESC LIMIT 1")
        return {"version": r["version"], "ts": r["ts"], "author": r["author"], "reason": r["reason"],
                "rules": json.loads(r["rules"])}

    def versions(self, limit=20):
        rows = self.db.query("SELECT version, ts, author, reason, active FROM security_rulesets "
                             "ORDER BY version DESC LIMIT ?", (limit,))
        return rows

    def _save(self, rules: dict, author: str, reason: str, ledger: bool = True) -> int:
        v = (self.db.one("SELECT MAX(version) v FROM security_rulesets")["v"] or 0) + 1
        self.db.execute("UPDATE security_rulesets SET active=0")
        self.db.execute("INSERT INTO security_rulesets VALUES (?,?,?,?,?,1)",
                        (v, _now().isoformat(), author, reason, dumps(rules)))
        if ledger:
            self.hub.ledger.record("firewall_rules_changed", {"version": v, "author": author, "reason": reason,
                                                              "n_rules": len(rules["firewall"]),
                                                              "anti_spoofing": rules.get("anti_spoofing")},
                                   "security-center")
        return v

    def add_rule(self, rule: dict, author="web-ui") -> dict:
        cur = self.active()["rules"]
        rule = {"enabled": True, "dport": None, "limit_pps": None, "comment": "", "src": "any", "dst": "any",
                "proto": "any", **{k: v for k, v in rule.items() if v not in ("",)}, "origin": "manuel"}
        errs = validate_rule(rule)
        if errs:
            return {"ok": False, "errors": errs}
        nums = [int(r["id"].split("-")[-1]) for r in cur["firewall"] if r["id"].split("-")[-1].isdigit()]
        rule["id"] = f"FW-{max(nums + [0]) + 1}"
        if rule.get("dport") is not None:
            rule["dport"] = int(rule["dport"])
        pos = int(rule.pop("position", len(cur["firewall"])))
        cur["firewall"].insert(max(0, min(pos, len(cur["firewall"]))), rule)
        v = self._save(cur, author, f"ajout de {rule['id']}")
        return {"ok": True, "version": v, "rule": rule}

    def update_rule(self, rule_id: str, patch: dict, author="web-ui") -> dict:
        cur = self.active()["rules"]
        for i, r in enumerate(cur["firewall"]):
            if r["id"] == rule_id:
                if patch.get("delete"):
                    cur["firewall"].pop(i)
                    reason = f"suppression de {rule_id}"
                elif "move" in patch:
                    j = max(0, min(len(cur["firewall"]) - 1, i + int(patch["move"])))
                    cur["firewall"].insert(j, cur["firewall"].pop(i))
                    reason = f"déplacement de {rule_id}"
                else:
                    nr = {**r, **{k: v for k, v in patch.items() if k in r and k != "id"}}
                    errs = validate_rule(nr)
                    if errs:
                        return {"ok": False, "errors": errs}
                    cur["firewall"][i] = nr
                    reason = f"modification de {rule_id}"
                return {"ok": True, "version": self._save(cur, author, reason)}
        return {"ok": False, "errors": [f"règle {rule_id} introuvable"]}

    def update_acl(self, patch: dict, author="web-ui") -> dict:
        cur = self.active()["rules"]
        reason = []
        if "anti_spoofing" in patch:
            cur["anti_spoofing"] = bool(patch["anti_spoofing"])
            reason.append(f"anti-usurpation {'activé' if cur['anti_spoofing'] else 'désactivé'}")
        if "unknown_imsi" in patch:
            cur["acl"]["unknown_imsi"] = patch["unknown_imsi"]
            reason.append(f"IMSI inconnu : {patch['unknown_imsi']}")
        if "registration_limit_per_min" in patch:
            lim = patch["registration_limit_per_min"]
            cur["acl"]["registration_limit_per_min"] = int(lim) if lim else None
            reason.append(f"limite d'enregistrement : {lim or 'aucune'}")
        if patch.get("subscriber"):
            s = patch["subscriber"]
            subs = [x for x in cur["acl"]["subscribers"] if x["imsi"] != s["imsi"]]
            if s.get("status") in ("authorized", "blocked"):
                subs.append({"imsi": s["imsi"], "status": s["status"]})
            cur["acl"]["subscribers"] = sorted(subs, key=lambda x: x["imsi"])
            reason.append(f"abonné {mask_imsi(s['imsi'])} : {s.get('status', 'retiré')}")
        if patch.get("slice_flow"):
            f = patch["slice_flow"]
            cur["acl"]["slice_flows"] = [x for x in cur["acl"]["slice_flows"] if x["slice"] != f["slice"]] + [f]
            reason.append(f"flux autorisés {f['slice']} : {f['allow']}")
        if not reason:
            return {"ok": False, "errors": ["aucune modification"]}
        return {"ok": True, "version": self._save(cur, author, " ; ".join(reason))}

    def reset_base(self, author="web-ui"):
        return {"ok": True, "version": self._save(base_ruleset(), author, "retour à la configuration de base")}

    def rollback(self, version: int, author="web-ui") -> dict:
        r = self.db.one("SELECT * FROM security_rulesets WHERE version=?", (version,))
        if not r:
            return {"ok": False, "errors": [f"version {version} introuvable"]}
        prev = self.active()["version"]
        v = self._save(json.loads(r["rules"]), author, f"retour arrière vers la version {version}", ledger=False)
        eid = self.hub.ledger.record("mitigation_rolled_back", {"from_version": prev, "to_version": version,
                                                                "new_version": v, "author": author},
                                     "security-center")
        self.db.execute("UPDATE mitigations SET status='annulée' WHERE ruleset_version > ? AND status='appliquée'",
                        (version,))
        self.log("rollback", "SEC", "info", f"Retour à la version {version} des règles (nouvelle version {v})")
        return {"ok": True, "version": v, "ledger_event_id": eid}

    def test_packet(self, packet: dict) -> dict:
        rs = self.active()
        d = evaluate(packet, rs["rules"])
        return {**d, "version": rs["version"], "packet": packet}

    def nftables(self) -> str:
        return to_nftables(self.active()["rules"])

    # ================================================================ journaux
    def log(self, origin, component, level, message, run_id=None, data=None, ts=None):
        self.db.execute("INSERT INTO security_logs (ts, origin, component, level, message, run_id, data) "
                        "VALUES (?,?,?,?,?,?,?)", ((ts or _now()).isoformat(), origin, component, level, message,
                                                   run_id, dumps(data) if data else None))

    def logs(self, limit=200, origin=None, run_id=None):
        q, p = "SELECT * FROM security_logs WHERE 1=1", []
        if origin:
            q += " AND origin=?"
            p.append(origin)
        if run_id:
            q += " AND run_id=?"
            p.append(run_id)
        q += " ORDER BY id DESC LIMIT ?"
        return self.db.query(q, tuple(p + [limit]))

    def ingest_real_event(self, e: dict):
        """Événements du collecteur (logs AMF / UDR réels)."""
        typ = str(e.get("type", ""))
        if typ in ("security_auth_failure", "failure"):
            self.log("real", "AMF" if "amf" in str(e.get("log", "")).lower() else "CORE", "warning",
                     (e.get("line") or typ)[:300], data={"ue_id": e.get("ue_id"), "type": typ})

    # ========================================================== laboratoire
    def scorer(self, df: pd.DataFrame) -> pd.DataFrame:
        sc = self.hub.score_anomalies(df)
        clf, _ = self.hub.models.get("anomaly_classifier")
        if clf is not None and hasattr(clf, "predict_proba"):
            try:
                sc["type_confidence"] = clf.predict_proba(sc[ANOMALY_NUM_FEATURES + ANOMALY_CAT_FEATURES]).max(axis=1)
            except Exception:
                pass
        return sc

    def scenarios(self):
        return [{"id": k, **v} for k, v in SCENARIOS.items()]

    def _gc(self):
        now = time.time()
        for k in [k for k, (t, _, _) in self.runs.items() if now - t > self.RUN_TTL_S]:
            self.runs.pop(k, None)

    def start_run(self, scenario: str, intensity: float = 1.0, mirror_live: bool = True, from_base: bool = True) -> dict:
        """from_base=True : l'expérience part de la configuration de base (sinon une protection déjà active
        masquerait l'attaque). Les règles actives ne changent qu'après confirmation de l'opérateur."""
        self._gc()
        rs = self.active()
        start_rules = base_ruleset() if from_base else rs["rules"]
        run = LabRun(scenario, start_rules, self.scorer, seed=int(time.time()) % 1000, intensity=intensity)
        det = run.run_until_detection()
        run_id = f"lab-{uuid.uuid4().hex[:8]}"
        t0 = _now() - timedelta(seconds=run.t)
        for lg in run.logs:
            self.log("simulation", lg["component"], lg["level"], lg["message"], run_id,
                     ts=t0 + timedelta(seconds=lg["t"]))
        alert_eid = None
        if det["detected"]:
            first = [d for d in run.detections if d["phase"] == "attack"][:5]
            alert_eid = self.hub.ledger.record("security_alert", {
                "run_id": run_id, "scenario": scenario, "origin": "simulation",
                "detection_delay_s": det["detection_t"] - run.baseline_s,
                "detections": first, "note": "anomalie détectée, attaque non confirmée"}, "security-center")
        mirrored = None
        if mirror_live and scenario == "dos" and self.hub.source == "synthetic_demo":
            mirrored = self.hub.inject_anomaly("ddos_flood", duration=45, n_ue=3)
        proposals = run.propose()
        meta = {"run_id": run_id, "scenario": scenario, "ruleset_version": rs["version"], "started": t0.isoformat(),
                "start_rules": "configuration de base" if from_base else f"règles actives v{rs['version']}",
                "alert_ledger_event_id": alert_eid, "proposals": proposals}
        self.runs[run_id] = (time.time(), run, meta)
        self.db.execute("INSERT INTO security_runs VALUES (?,?,?,?,?,?)",
                        (run_id, t0.isoformat(), scenario, "simulation", "en attente de confirmation",
                         dumps({"detection": det})))
        return {**meta, "info": SCENARIOS[scenario], "series": run.series, "logs": run.logs,
                "detections": run.detections, "detection": det,
                "phases": {"baseline": [0, run.baseline_s], "attack": [run.baseline_s, run.t]},
                "categories": CATEGORIES, "mirrored_live": mirrored, "origin": "simulation"}

    def mitigate(self, run_id: str, accept: list[int], operator: str = "opérateur") -> dict:
        item = self.runs.get(run_id)
        if not item:
            return {"ok": False, "errors": ["expérience expirée (redémarrage du backend) : relancez le scénario"]}
        _, run, meta = item
        chosen = [p for i, p in enumerate(meta["proposals"]) if i in set(accept)]
        prev_version = self.active()["version"]
        version = prev_version
        if chosen:
            new_rules = apply_proposals(self.active()["rules"], chosen)
            version = self._save(new_rules, operator, f"mitigation {run_id} : " + " ; ".join(p["title"] for p in chosen),
                                 ledger=False)
            run.apply(chosen)
        n0 = len(run.logs)
        start_t = run.t
        comparison = run.run_after()
        t0 = datetime.fromisoformat(meta["started"])
        for lg in run.logs[n0:]:
            self.log("simulation", lg["component"], lg["level"], lg["message"], run_id,
                     ts=t0 + timedelta(seconds=lg["t"]))
        eid = self.hub.ledger.record("mitigation_applied" if chosen else "mitigation_declined", {
            "run_id": run_id, "scenario": run.scenario, "operator": operator, "origin": "simulation",
            "rules": [p.get("rule", p) for p in chosen], "ruleset_version": version,
            "previous_version": prev_version, "before": comparison["before"], "after": comparison["after"]},
            "security-center")
        self.db.execute("INSERT INTO mitigations (ts, run_id, scenario, rules, ruleset_version, previous_version, "
                        "operator, status, before_after, ledger_event_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (_now().isoformat(), run_id, run.scenario, dumps(chosen), version, prev_version, operator,
                         "appliquée" if chosen else "refusée", dumps(comparison), eid))
        self.db.execute("UPDATE security_runs SET status=?, result=? WHERE run_id=?",
                        ("terminée", dumps({"comparison": comparison}), run_id))
        self.runs.pop(run_id, None)
        return {"ok": True, "run_id": run_id, "version": version, "previous_version": prev_version,
                "applied": chosen, "series": run.series[start_t:], "logs": run.logs[n0:],
                "detections": [d for d in run.detections if d["phase"] == "mitigated"],
                "comparison": comparison, "rule_hits": run.rule_hits, "ledger_event_id": eid,
                "alert_ledger_event_id": meta["alert_ledger_event_id"]}

    def mitigations(self, limit=30):
        rows = self.db.query("SELECT * FROM mitigations ORDER BY id DESC LIMIT ?", (limit,))
        for r in rows:
            r["rules"] = json.loads(r["rules"] or "[]")
            r["before_after"] = json.loads(r["before_after"] or "{}")
        return rows

    # ============================================================ supervision
    def dashboard(self) -> dict:
        since = (_now() - timedelta(minutes=15)).isoformat()
        alerts = self.db.query("SELECT score, threshold, predicted_type, metrics, status FROM alerts WHERE ts >= ?",
                               (since,))
        cats: dict[str, int] = {}
        for a in alerts:
            m = json.loads(a["metrics"] or "{}")
            c = categorize(a["predicted_type"], a["score"] or 0, a["threshold"] or 0, m.get("cell_load", 0) or 0,
                           None, m)
            cats[c] = cats.get(c, 0) + 1
        open_alerts = sum(1 for a in alerts if a["status"] in ("New", "Investigating"))
        sec = self.db.query("SELECT level, origin, COUNT(*) n FROM security_logs WHERE ts >= ? GROUP BY level, origin",
                            (since,))
        real_fail = sum(r["n"] for r in sec if r["origin"] == "real")
        warn = sum(r["n"] for r in sec if r["level"] in ("warning", "alert"))
        rs = self.active()
        last_mit = self.db.one("SELECT ts, scenario, status, ruleset_version FROM mitigations ORDER BY id DESC LIMIT 1")
        state = "incident" if open_alerts >= 5 or real_fail >= 10 else ("surveillance" if open_alerts or warn else "calme")
        return {"state": state, "window_min": 15, "ai_alerts": len(alerts), "open_alerts": open_alerts,
                "categories": [{"key": k, "label": CATEGORIES[k], "n": cats.get(k, 0)} for k in CATEGORIES],
                "security_events": warn, "real_auth_failures": real_fail,
                "ruleset": {"version": rs["version"], "n_firewall": len(rs["rules"]["firewall"]),
                            "anti_spoofing": rs["rules"].get("anti_spoofing"),
                            "blocked_subscribers": sum(1 for s in rs["rules"]["acl"]["subscribers"]
                                                       if s["status"] == "blocked")},
                "last_mitigation": last_mit, "mode": self.hub.source}

    def real_compare(self, before: list[str], after: list[str]) -> dict:
        """Avant/après sur des MESURES RÉELLES (fenêtres choisies par l'opérateur)."""
        def agg(win):
            rows = self.db.query("SELECT latency_ms, throughput_mbps, packet_loss_pct, cpu_pct FROM metrics "
                                 "WHERE source='real_5g' AND ts >= ? AND ts <= ?", (win[0], win[1]))
            n_al = self.db.one("SELECT COUNT(*) c FROM alerts WHERE source='real_5g' AND ts >= ? AND ts <= ?",
                               (win[0], win[1]))["c"]
            if not rows:
                return None
            d = pd.DataFrame(rows)
            return {"latency_ms": round(float(d["latency_ms"].mean()), 2),
                    "throughput_mbps": round(float(d["throughput_mbps"].mean()), 2),
                    "loss_pct": round(float(d["packet_loss_pct"].mean()), 3),
                    "cpu_pct": round(float(d["cpu_pct"].mean()), 1) if d["cpu_pct"].notna().any() else None,
                    "alerts": int(n_al), "suspicious": None, "n_measures": len(d)}
        return {"before": agg(before), "after": agg(after), "origin": "mesures réelles (real_5g)",
                "note": "le trafic suspect n'est pas mesuré par le collecteur : comparer les journaux nftables"}
