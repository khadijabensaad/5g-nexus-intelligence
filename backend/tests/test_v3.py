"""Tests v3 : sécurité (atelier 27), Fabric (atelier 21), architecture et intégration (atelier 28).

Lancer : cd backend && python tests/test_v3.py
Aucun réseau Fabric n'est nécessaire : on vérifie l'état « indisponible » réel et la logique des verdicts
avec une passerelle de test. Le déploiement Fabric se prouve avec deploy/fabric/fabric_proof.sh.
"""
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from nexus_core.security_lab import (LabRun, apply_proposals, base_ruleset, categorize, evaluate, to_nftables,
                                     validate_rule)


def _hub(tmp):
    os.environ["NEXUS_DB_PATH"] = os.path.join(tmp, "t.db")
    import importlib
    import app.config as cfg
    importlib.reload(cfg)
    from app.services.hub import Hub
    h = Hub(cfg.settings)
    h.models.ensure(False)
    return h


def test_firewall_first_match_and_default():
    rs = base_ruleset()
    assert evaluate({"src": "10.45.0.5", "dst": "8.8.8.8", "proto": "tcp", "dport": 443}, rs)["rule"] == "FW-4"
    assert evaluate({"src": "192.168.163.128", "dst": "192.168.163.129", "proto": "sctp", "dport": 38412}, rs)["rule"] == "FW-1"
    assert evaluate({"src": "172.16.0.1", "dst": "1.1.1.1", "proto": "udp", "dport": 53}, rs)["rule"] == "DEFAULT"
    rs2 = apply_proposals(rs, [{"kind": "firewall", "rule": {"id": "FW-M1", "enabled": True, "action": "deny", "proto": "udp",
                                                         "src": "10.45.0.14/32", "dst": "any", "dport": None, "limit_pps": None}}])
    d = evaluate({"src": "10.45.0.14", "dst": "10.45.0.1", "proto": "udp", "dport": 9}, rs2)
    assert d["verdict"] == "deny" and d["rule"] == "FW-M1", d        # placée AVANT la règle générique FW-4


def test_acl_and_anti_spoofing():
    rs = base_ruleset()
    spoof = {"src": "10.45.0.4", "session_ip": "10.45.0.14", "dst": "203.0.113.10", "proto": "udp", "dport": 53}
    assert evaluate(spoof, rs)["verdict"] == "allow"
    rs["anti_spoofing"] = True
    assert evaluate(spoof, rs)["rule"] == "ANTI-SPOOF"
    assert evaluate({"imsi": "999700000000099", "src": "x", "dst": "y"}, rs)["rule"] == "ACL-UDM"
    rs = apply_proposals(rs, [{"kind": "acl_block", "imsi": "999700000000001"}])
    assert evaluate({"imsi": "999700000000001", "src": "x", "dst": "y"}, rs)["rule"] == "ACL-SUB"
    mm = {"src": "10.45.0.6", "dst": "203.0.113.10", "proto": "tcp", "dport": 443, "slice": "mMTC"}
    assert evaluate(mm, rs)["rule"] == "ACL-mMTC"


def test_rule_validation_and_nftables():
    assert validate_rule({"action": "limit", "proto": "udp", "src": "10.45.0.0/16", "dst": "any"})   # plafond manquant
    assert validate_rule({"action": "deny", "proto": "udp", "src": "pas-une-ip", "dst": "any"})
    assert not validate_rule({"action": "deny", "proto": "udp", "src": "10.45.0.14/32", "dst": "any", "dport": 9})
    nft = to_nftables(apply_proposals(base_ruleset(), [{"kind": "anti_spoofing"}]))
    assert "table inet nexus_fw" in nft and "ANTI-SPOOF" in nft and "nft delete table" in nft


def test_categories_never_confirm_attack():
    assert categorize("ddos_flood", 0.01, 0.07) == "normal"
    assert categorize("ddos_flood", 0.01, 0.07, cell_load=0.9) == "congestion"
    assert categorize("ddos_flood", 0.3, 0.07, confidence=0.8) == "dos_suspected"
    assert categorize("ddos_flood", 0.3, 0.07, confidence=0.2) == "unclassified"
    assert categorize("atypical", 0.3, 0.07, metrics={"cpu_pct": 97}) == "upf_overload"
    assert categorize("signal_drop", 0.3, 0.07) == "unclassified"


def test_lab_without_ai_protection_restores_network():
    for sc in ("dos", "spoofing", "intrusion"):
        r = LabRun(sc, base_ruleset(), scorer=None, seed=5)
        r.run_until_detection()
        r.apply(r.propose())
        c = r.run_after()
        b, a = c["before"], c["after"]
        assert a["suspicious"] < 0.1 * max(b["suspicious"], 1e-9), (sc, b, a)
        if sc == "dos":
            assert b["loss_pct"] > 10 and a["loss_pct"] < 2, (b, a)
        if sc == "intrusion":
            assert a["cpu_pct"] < b["cpu_pct"], (b, a)


def test_security_service_end_to_end_with_ai_and_ledger():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        h = _hub(tmp)
        sec = h.security
        r = sec.start_run("dos", mirror_live=False)
        assert r["detection"]["detected"]
        cats = {d["category"] for d in r["detections"] if d["phase"] == "attack"}
        assert cats & {"dos_suspected", "upf_overload", "packet_loss", "unclassified"}
        v0 = sec.active()["version"]
        m = sec.mitigate(r["run_id"], list(range(len(r["proposals"]))))
        assert m["ok"] and m["version"] == v0 + 1
        assert h.ledger.verify(m["ledger_event_id"])["verdict"] == "INTÈGRE"
        rb = sec.rollback(v0)
        assert rb["ok"] and sec.active()["rules"]["firewall"] == base_ruleset()["firewall"]
        types = h.ledger.status()["by_type"]
        assert types.get("security_alert") and types.get("mitigation_applied") and types.get("mitigation_rolled_back")
        h.db.close()


class FakeFabric:
    """Passerelle de test : simule uniquement les RÉPONSES de Fabric pour vérifier les verdicts."""
    def __init__(self, state):
        self.state, self.queued = state, []

    def enqueue(self, ids):
        self.queued += ids

    def verify_event(self, event_id, recomputed):
        if self.state == "mismatch":
            return {"state": "mismatch", "onchain_hash": "0" * 64, "tx_id": "t"}
        return {"state": self.state, "tx_id": "t" if self.state == "ok" else None, "onchain_hash": recomputed}


def test_ledger_verdicts_with_fabric_states():
    from app.services.ledger import LocalLedger
    from app.storage.db import DB
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        db = DB(__import__("pathlib").Path(tmp) / "l.db")
        expected = {"ok": "INTÈGRE", "pending": "TRANSACTION EN ATTENTE", "unavailable": "FABRIC INDISPONIBLE",
                    "mismatch": "FALSIFICATION DÉTECTÉE"}
        for state, verdict in expected.items():
            fab = FakeFabric(state)
            led = LocalLedger(db, fab)
            eid = led.record("security_alert", {"x": state}, "test")
            assert eid in fab.queued                       # les types importants partent dans la file Fabric
            assert led.verify(eid)["verdict"] == verdict, state
            assert [s["key"] for s in led.verify(eid)["steps"]] == ["event", "hash", "tx", "block", "verify", "result"]
        led = LocalLedger(db, FakeFabric("ok"))
        led.record("metrics_digest", {"n": 1}, "test")
        assert not led.fabric.queued                       # les empreintes de mesures restent locales
        db.close()


def test_fabric_gateway_reports_unavailable_honestly():
    from app.services.fabric import FabricGateway
    from app.storage.db import DB

    class S:
        fabric_samples_dir = "/nonexistent/fabric-samples"
        fabric_channel, fabric_chaincode, fabric_policy = "nexuschannel", "nexusevents", "AND('Org1MSP.peer','Org2MSP.peer')"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        db = DB(__import__("pathlib").Path(tmp) / "f.db")
        gw = FabricGateway(db, S())
        st = gw.status()
        assert st["available"] is False and "peer" in st["reason"]
        p = gw.proof()
        assert p["ok"] is False and gw.proofs()[0]["ok"] == 0
        gw.enqueue(["evt-1"])
        assert gw.flush_once()["sent"] == 0              # rien n'est marqué « ancré » sans Fabric
        assert db.one("SELECT status FROM fabric_anchors WHERE event_id='evt-1'")["status"] == "pending"
        db.close()


def test_architecture_fidelity_and_integration():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        h = _hub(tmp)
        # l'état réel de Kubernetes dépend de la machine : on fixe la réponse « aucun cluster »
        h.infra.k8s_available = lambda: (False, "kubectl présent, aucun cluster joignable")
        for _ in range(3):
            h.tick()
        v = h.architecture.view()
        n = {x["id"]: x for x in v["nodes"]}
        assert n["amf"]["status"] == "declared" and n["amf"]["facts"]["ip"] == "192.168.163.129"
        assert n["amf"]["ports"] == []                          # aucun port inventé sans inventaire
        assert n["k8s"]["status"] == "not_deployed"
        h.architecture.ingest_inventory({"host": "vm1", "role": "core", "nfs": {
            "amf": {"unit": "open5gs-amfd", "state": "active", "endpoints": {"ngap": [{"address": "192.168.163.129"}]}},
            "smf": {"unit": "open5gs-smfd", "state": "failed", "endpoints": {}}}})
        n = {x["id"]: x for x in h.architecture.view()["nodes"]}
        assert n["amf"]["status"] == "verified" and n["amf"]["ports"][0]["address"] == "192.168.163.129"
        assert n["smf"]["status"] == "down"
        assert set(v["flows"]) >= {"registration", "authentication", "session", "data", "handover"}
        run = h.integration.start("dos", pace_s=0.01)
        for _ in range(600):
            r = h.integration.get(run["run_id"])
            if r["status"] == "waiting_operator":
                h.integration.confirm(run["run_id"], True)
            if r["status"] in ("done", "failed"):
                break
            time.sleep(0.05)
        assert r["status"] == "done", [(s["key"], s["status"], s["evidence"]) for s in r["steps"]]
        assert r["steps"][-1]["data"]["verdict"] == "INTÈGRE"
        assert {s["source"] for s in r["steps"]} >= {"jumeau", "simulé", "opérateur", "réel"}
        h.db.close()


if __name__ == "__main__":
    fns = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for f in fns:
        f()
        print("OK", f.__name__)
    print(f"{len(fns)} tests v3 réussis")