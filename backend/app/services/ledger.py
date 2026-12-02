"""Atelier 21 – Blockchain : intégrité et auditabilité des événements réseau.

Principe (identique dans les deux modes) :
  * le CONTENU de l'événement reste hors chaîne (table offchain_events) ;
  * seule l'empreinte SHA-256 du contenu canonique + des métadonnées va sur la chaîne ;
  * vérifier = recalculer le hash du contenu hors chaîne et le comparer à la chaîne.

Modes :
  local  -> chaîne de blocs SHA-256 dans SQLite (fonctionne partout, démonstration / dev) ;
  fabric -> Hyperledger Fabric (test-network fabric-samples) via le CLI `peer`,
            chaincode `nexusevents` (blockchain/chaincode/nexus-events). La chaîne locale
            est conservée comme index pour l'explorateur ; la preuve fait foi sur Fabric.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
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


class LocalLedger:
    mode = "local"

    def __init__(self, db: DB):
        self.db = db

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
        tx_ids = self._anchor(prepared)
        self.db.execute("INSERT INTO ledger_blocks VALUES (?,?,?,?,?,?)", (height, ts, prev, mr, bh, len(prepared)))
        self.db.executemany("INSERT OR REPLACE INTO ledger_events VALUES (?,?,?,?,?,?,?)",
                            [(p[0], height, p[1]["ts"], p[1]["event_type"], p[1]["source"], p[3], tx_ids.get(p[0], ""))
                             for p in prepared])
        self.db.executemany("INSERT OR REPLACE INTO offchain_events VALUES (?,?,NULL)", [(p[0], p[2]) for p in prepared])
        return [p[0] for p in prepared]

    def record(self, event_type: str, payload: dict, source: str = "unknown") -> str:
        return self.record_batch([{"event_type": event_type, "payload": payload, "source": source}])[0]

    def _anchor(self, prepared) -> dict:
        return {}

    # ------------------------------------------------------------- lecture
    def status(self) -> dict:
        n = self.db.one("SELECT COUNT(*) c FROM ledger_events")["c"]
        last = self.db.one("SELECT * FROM ledger_blocks ORDER BY height DESC LIMIT 1")
        le = self.db.one("SELECT * FROM ledger_events ORDER BY ts DESC LIMIT 1")
        types = self.db.query("SELECT event_type, COUNT(*) n FROM ledger_events GROUP BY event_type")
        return {"mode": self.mode, "n_events": n, "n_blocks": (last["height"] + 1) if last else 0,
                "last_block": last, "last_event": le, "by_type": {t["event_type"]: t["n"] for t in types}}

    def events(self, limit=100, offset=0, event_type: str | None = None):
        q = "SELECT * FROM ledger_events"
        p: list = []
        if event_type:
            q += " WHERE event_type=?"
            p.append(event_type)
        q += " ORDER BY block_height DESC, ts DESC LIMIT ? OFFSET ?"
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
        return e

    # ---------------------------------------------------------- vérification
    def verify(self, event_id: str) -> dict:
        e = self.db.one("SELECT * FROM ledger_events WHERE event_id=?", (event_id,))
        if not e:
            return {"event_id": event_id, "found": False}
        off = self.db.one("SELECT payload FROM offchain_events WHERE event_id=?", (event_id,))
        recomputed = sha256(off["payload"]) if off else None
        onchain = self._onchain_hash(event_id) or e["payload_hash"]
        ok = recomputed == onchain
        blk = self._verify_block(e["block_height"])
        return {"event_id": event_id, "found": True, "onchain_hash": onchain, "recomputed_hash": recomputed,
                "integrity_ok": ok, "block_ok": blk["ok"], "block": blk, "mode": self.mode,
                "verdict": "INTÈGRE" if ok and blk["ok"] else "FALSIFICATION DÉTECTÉE",
                "verified_at": datetime.now(timezone.utc).isoformat()}

    def _onchain_hash(self, event_id) -> str | None:
        return None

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


class FabricLedger(LocalLedger):
    """Ancrage sur Hyperledger Fabric (test-network) via `peer chaincode invoke/query`."""
    mode = "fabric"

    def __init__(self, db: DB, samples_dir: str, channel: str, chaincode: str):
        super().__init__(db)
        self.samples = samples_dir
        self.channel = channel
        self.cc = chaincode
        tn = os.path.join(samples_dir, "test-network")
        org = os.path.join(tn, "organizations")
        self.orderer_ca = os.path.join(org, "ordererOrganizations/example.com/tlsca/tlsca.example.com-cert.pem")
        self.org1_ca = os.path.join(org, "peerOrganizations/org1.example.com/tlsca/tlsca.org1.example.com-cert.pem")
        self.org2_ca = os.path.join(org, "peerOrganizations/org2.example.com/tlsca/tlsca.org2.example.com-cert.pem")
        self.env = dict(os.environ)
        self.env.update({
            "PATH": os.path.join(samples_dir, "bin") + os.pathsep + os.environ.get("PATH", ""),
            "FABRIC_CFG_PATH": os.path.join(samples_dir, "config"),
            "CORE_PEER_TLS_ENABLED": "true", "CORE_PEER_LOCALMSPID": "Org1MSP",
            "CORE_PEER_TLS_ROOTCERT_FILE": self.org1_ca,
            "CORE_PEER_MSPCONFIGPATH": os.path.join(org, "peerOrganizations/org1.example.com/users/Admin@org1.example.com/msp"),
            "CORE_PEER_ADDRESS": "localhost:7051",
        })
        self.last_error = ""

    def _peer(self, args: list[str]) -> subprocess.CompletedProcess:
        return subprocess.run(["peer"] + args, env=self.env, capture_output=True, text=True, timeout=30)

    def _anchor(self, prepared) -> dict:
        tx = {}
        for eid, body, _c, h in prepared:
            args = json.dumps({"function": "RecordEvent",
                               "Args": [eid, body["event_type"], str(body["ts"]), body["source"], h]})
            r = self._peer(["chaincode", "invoke", "-o", "localhost:7050", "--ordererTLSHostnameOverride",
                            "orderer.example.com", "--tls", "--cafile", self.orderer_ca, "-C", self.channel,
                            "-n", self.cc, "--peerAddresses", "localhost:7051", "--tlsRootCertFiles", self.org1_ca,
                            "--peerAddresses", "localhost:9051", "--tlsRootCertFiles", self.org2_ca,
                            "--waitForEvent", "-c", args])
            if r.returncode == 0:
                out = r.stderr + r.stdout
                tx[eid] = out.split("txid [")[1].split("]")[0] if "txid [" in out else "fabric-ok"
            else:
                self.last_error = r.stderr[-500:]
                tx[eid] = "FABRIC_ERROR"
        return tx

    def _onchain_hash(self, event_id):
        r = self._peer(["chaincode", "query", "-C", self.channel, "-n", self.cc,
                        "-c", json.dumps({"function": "GetEvent", "Args": [event_id]})])
        if r.returncode != 0:
            self.last_error = r.stderr[-500:]
            return None
        try:
            return json.loads(r.stdout)["payloadHash"]
        except Exception:
            return None

    def status(self):
        s = super().status()
        s.update({"fabric_channel": self.channel, "fabric_chaincode": self.cc, "fabric_last_error": self.last_error})
        return s


def make_ledger(db: DB, settings) -> LocalLedger:
    if settings.blockchain_mode == "fabric":
        return FabricLedger(db, settings.fabric_samples_dir, settings.fabric_channel, settings.fabric_chaincode)
    return LocalLedger(db)
