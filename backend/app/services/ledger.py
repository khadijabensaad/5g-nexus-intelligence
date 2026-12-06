"""Atelier 21 – Blockchain : intégrité et auditabilité des événements réseau.

Principe (identique dans les deux modes) :
  * le CONTENU de l'événement reste hors chaîne (table offchain_events) ;
  * seule l'empreinte SHA-256 du contenu canonique + des métadonnées va sur la chaîne ;
  * vérifier = recalculer le hash du contenu hors chaîne et le comparer à la chaîne.

Modes :
  local  -> chaîne de blocs SHA-256 dans SQLite (fonctionne partout, démonstration / dev) ;
  fabric -> la chaîne locale reste l'index de l'explorateur ET les événements importants sont
            ancrés sur Hyperledger Fabric 2.5 (Org1 + Org2, canal `nexuschannel`, chaincode
            `nexusevents`) par une file d'attente asynchrone (services/fabric.py).
            Le mode local n'est PAS une preuve de déploiement Fabric : la page Blockchain
            distingue les deux.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone

from ..storage.db import DB

GENESIS = "0" * 64


def canonical(payload: dict) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str, ensure_ascii=False)


def sha256(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def merkle_root(hashes: list[str]) -> str:
    if not hashes:
        return sha256("")
    level = hashes[:]
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])
        level = [sha256(level[i] + level[i + 1]) for i in range(0, len(level), 2)]
    return level[0]


# Événements ancrés sur Fabric (les autres restent dans la chaîne locale : une transaction Fabric
# coûte ~2 s, on n'y envoie que ce qui doit être opposable : sécurité, alertes, décisions, événements réels).
ANCHOR_PREFIXES = ("security_", "mitigation_", "firewall_", "real_", "anomaly_alert", "alert_status_change",
                   "optimization_applied", "config_change", "integration_", "fabric_")


class LocalLedger:
    """Chaîne SHA-256 locale (toujours active). Si `fabric` est fourni, les événements importants
    sont AUSSI ancrés sur Hyperledger Fabric, de façon asynchrone (jamais dans la boucle temps réel)."""

    def __init__(self, db: DB, fabric=None):
        self.db = db
        self.fabric = fabric
        self.mode = "fabric" if fabric else "local"

    @staticmethod
    def should_anchor(event_type: str) -> bool:
        return event_type.startswith(ANCHOR_PREFIXES)

    # ------------------------------------------------------------- écriture
    def record_batch(self, events: list[dict]) -> list[str]:
        """events: [{event_type, source, payload}] -> un bloc contenant tous les événements."""
        if not events:
            return []
        ts = datetime.now(timezone.utc).isoformat()
        prepared = []
        for e in events:
            eid = e.get("event_id") or f"evt-{uuid.uuid4().hex[:16]}"
            body = {"event_id": eid, "event_type": e["event_type"], "source": e.get("source", "unknown"),
                    "ts": e.get("ts", ts), "data": e.get("payload", {})}
            c = canonical(body)
            prepared.append((eid, body, c, sha256(c)))
        last = self.db.one("SELECT height, block_hash FROM ledger_blocks ORDER BY height DESC LIMIT 1")
        height = (last["height"] + 1) if last else 0
        prev = last["block_hash"] if last else GENESIS
        mr = merkle_root([p[3] for p in prepared])
        bh = sha256(f"{height}|{ts}|{prev}|{mr}")
        self.db.execute("INSERT INTO ledger_blocks VALUES (?,?,?,?,?,?)", (height, ts, prev, mr, bh, len(prepared)))
        self.db.executemany("INSERT OR REPLACE INTO ledger_events VALUES (?,?,?,?,?,?,?)",
                            [(p[0], height, p[1]["ts"], p[1]["event_type"], p[1]["source"], p[3], "")
                             for p in prepared])
        self.db.executemany("INSERT OR REPLACE INTO offchain_events VALUES (?,?,NULL)", [(p[0], p[2]) for p in prepared])
        if self.fabric:
            self.fabric.enqueue([p[0] for p in prepared if self.should_anchor(p[1]["event_type"])])
        return [p[0] for p in prepared]

    def record(self, event_type: str, payload: dict, source: str = "unknown") -> str:
        return self.record_batch([{"event_type": event_type, "payload": payload, "source": source}])[0]

    # ------------------------------------------------------------- lecture
    def status(self) -> dict:
        n = self.db.one("SELECT COUNT(*) c FROM ledger_events")["c"]
        last = self.db.one("SELECT * FROM ledger_blocks ORDER BY height DESC LIMIT 1")
        le = self.db.one("SELECT * FROM ledger_events ORDER BY ts DESC LIMIT 1")
        types = self.db.query("SELECT event_type, COUNT(*) n FROM ledger_events GROUP BY event_type")
        out = {"mode": self.mode, "n_events": n, "n_blocks": (last["height"] + 1) if last else 0,
               "last_block": last, "last_event": le, "by_type": {t["event_type"]: t["n"] for t in types}}
        anchors = {r["status"]: r["n"] for r in self.db.query(
            "SELECT status, COUNT(*) n FROM fabric_anchors GROUP BY status")}
        out["anchors"] = {"pending": anchors.get("pending", 0), "committed": anchors.get("committed", 0),
                          "error": anchors.get("error", 0)}
        out["fabric_enabled"] = bool(self.fabric)
        return out

    def events(self, limit=100, offset=0, event_type: str | None = None):
        q = ("SELECT e.*, a.status AS fabric_status, a.tx_id AS fabric_tx_id FROM ledger_events e "
             "LEFT JOIN fabric_anchors a ON a.event_id = e.event_id")
        p: list = []
        if event_type:
            q += " WHERE e.event_type LIKE ?"
            p.append(event_type.rstrip("*") + "%" if event_type.endswith("*") else event_type)
        q += " ORDER BY e.block_height DESC, e.ts DESC LIMIT ? OFFSET ?"
        return self.db.query(q, tuple(p + [limit, offset]))

    def blocks(self, limit=20):
        return self.db.query("SELECT * FROM ledger_blocks ORDER BY height DESC LIMIT ?", (limit,))

    def event_detail(self, event_id: str):
        e = self.db.one("SELECT * FROM ledger_events WHERE event_id=?", (event_id,))
        if not e:
            return None
        off = self.db.one("SELECT payload, original_payload FROM offchain_events WHERE event_id=?", (event_id,))
        e["offchain_payload"] = json.loads(off["payload"]) if off else None
        e["tampered_demo_active"] = bool(off and off["original_payload"])
        e["block"] = self.db.one("SELECT * FROM ledger_blocks WHERE height=?", (e["block_height"],))
        e["fabric"] = self.db.one("SELECT * FROM fabric_anchors WHERE event_id=?", (event_id,))
        return e

    # ---------------------------------------------------------- vérification
    def verify(self, event_id: str) -> dict:
        """Vérification en 6 étapes (pipeline pédagogique) :
        événement -> SHA-256 recalculé -> transaction -> bloc -> comparaison -> verdict."""
        e = self.db.one("SELECT * FROM ledger_events WHERE event_id=?", (event_id,))
        if not e:
            return {"event_id": event_id, "found": False}
        off = self.db.one("SELECT payload FROM offchain_events WHERE event_id=?", (event_id,))
        recomputed = sha256(off["payload"]) if off else None
        local_ok = recomputed == e["payload_hash"]
        blk = self._verify_block(e["block_height"])
        fab = self.fabric.verify_event(event_id, recomputed) if self.fabric else {"state": "disabled"}
        if not local_ok or not blk["ok"] or fab["state"] == "mismatch":
            verdict = "FALSIFICATION DÉTECTÉE"
        elif fab["state"] == "pending":
            verdict = "TRANSACTION EN ATTENTE"
        elif fab["state"] == "unavailable":
            verdict = "FABRIC INDISPONIBLE"
        else:
            verdict = "INTÈGRE"
        integrity_ok = local_ok and fab["state"] != "mismatch"
        steps = [
            {"key": "event", "ok": True, "value": e["event_type"], "detail": e["source"]},
            {"key": "hash", "ok": recomputed is not None, "value": recomputed},
            {"key": "tx", "ok": fab["state"] in ("ok", "mismatch") or not self.fabric,
             "state": fab["state"], "value": fab.get("tx_id") or ("chaîne locale" if not self.fabric else None)},
            {"key": "block", "ok": blk["ok"], "value": e["block_height"], "fabric_height": fab.get("channel_height")},
            {"key": "verify", "ok": integrity_ok, "onchain": fab.get("onchain_hash") or e["payload_hash"],
             "recomputed": recomputed},
            {"key": "result", "ok": verdict == "INTÈGRE", "value": verdict},
        ]
        return {"event_id": event_id, "found": True, "onchain_hash": e["payload_hash"], "recomputed_hash": recomputed,
                "integrity_ok": integrity_ok, "local_ok": local_ok, "block_ok": blk["ok"], "block": blk,
                "fabric": fab, "mode": self.mode, "verdict": verdict, "steps": steps,
                "verified_at": datetime.now(timezone.utc).isoformat()}

    def _verify_block(self, height: int) -> dict:
        b = self.db.one("SELECT * FROM ledger_blocks WHERE height=?", (height,))
        hs = [r["payload_hash"] for r in self.db.query(
            "SELECT payload_hash FROM ledger_events WHERE block_height=? ORDER BY rowid", (height,))]
        mr = merkle_root(hs)
        bh = sha256(f"{b['height']}|{b['ts']}|{b['prev_hash']}|{mr}")
        prev = self.db.one("SELECT block_hash FROM ledger_blocks WHERE height=?", (height - 1,))
        link = (prev["block_hash"] if prev else GENESIS) == b["prev_hash"]
        return {"height": height, "ok": mr == b["merkle_root"] and bh == b["block_hash"] and link,
                "merkle_ok": mr == b["merkle_root"], "hash_ok": bh == b["block_hash"], "link_ok": link}

    def verify_chain(self) -> dict:
        bad = []
        for b in self.db.query("SELECT height FROM ledger_blocks ORDER BY height"):
            r = self._verify_block(b["height"])
            if not r["ok"]:
                bad.append(r)
        tampered = []
        for r in self.db.query("SELECT e.event_id, e.payload_hash, o.payload FROM ledger_events e "
                               "JOIN offchain_events o ON o.event_id=e.event_id"):
            if sha256(r["payload"]) != r["payload_hash"]:
                tampered.append(r["event_id"])
        return {"chain_ok": not bad, "invalid_blocks": bad, "tampered_events": tampered,
                "n_checked": self.db.one("SELECT COUNT(*) c FROM ledger_events")["c"]}

    # --------------------------------------------- démonstration contrôlée
    def tamper_demo(self, event_id: str) -> dict:
        off = self.db.one("SELECT payload, original_payload FROM offchain_events WHERE event_id=?", (event_id,))
        if not off:
            return {"ok": False, "error": "événement inconnu"}
        body = json.loads(off["payload"])
        data = body.get("data", {})
        # modification non autorisée simulée : on « améliore » une métrique
        for k in ("latency_ms", "score", "packet_loss_pct", "probability"):
            if k in data and isinstance(data[k], (int, float)):
                data[k] = round(data[k] * 0.1, 4)
                break
        else:
            data["tampered"] = True
        body["data"] = data
        self.db.execute("UPDATE offchain_events SET original_payload=COALESCE(original_payload, payload), payload=? "
                        "WHERE event_id=?", (canonical(body), event_id))
        return {"ok": True, "event_id": event_id, "modified_payload": body,
                "explanation": "Le contenu hors chaîne a été modifié localement. La vérification doit échouer."}

    def restore(self, event_id: str) -> dict:
        self.db.execute("UPDATE offchain_events SET payload=original_payload, original_payload=NULL "
                        "WHERE event_id=? AND original_payload IS NOT NULL", (event_id,))
        return {"ok": True, "event_id": event_id}


def make_ledger(db: DB, settings) -> LocalLedger:
    if settings.blockchain_mode == "fabric":
        from .fabric import FabricGateway
        gw = FabricGateway(db, settings)
        gw.start()
        return LocalLedger(db, gw)
    return LocalLedger(db)
