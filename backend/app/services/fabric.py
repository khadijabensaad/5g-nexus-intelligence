"""Atelier 21 — Passerelle Hyperledger Fabric 2.5 (réseau test-network de fabric-samples).

Topologie déployée par deploy/fabric/setup_fabric.sh :
  * Org1MSP : peer0.org1.example.com:7051 + CA
  * Org2MSP : peer0.org2.example.com:9051 + CA
  * OrdererMSP : orderer.example.com:7050 (Raft)
  * canal `nexuschannel`, chaincode `nexusevents`, politique AND('Org1MSP.peer','Org2MSP.peer')

Le backend parle à Fabric avec le CLI officiel `peer` (aucune dépendance Python supplémentaire).
Il doit donc tourner sur la même machine que le réseau Fabric (VM Ubuntu).

Rien n'est simulé ici : si `peer` ou les certificats manquent, l'état est « unavailable » et
l'interface affiche FABRIC INDISPONIBLE.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
import time
import uuid
from datetime import datetime, timezone

from ..storage.db import DB, dumps

COMPONENTS = [
    {"id": "orderer", "name": "orderer.example.com", "org": "OrdererMSP", "kind": "orderer", "port": 7050},
    {"id": "peer0.org1", "name": "peer0.org1.example.com", "org": "Org1MSP", "kind": "peer", "port": 7051},
    {"id": "peer0.org2", "name": "peer0.org2.example.com", "org": "Org2MSP", "kind": "peer", "port": 9051},
    {"id": "ca_org1", "name": "ca_org1", "org": "Org1MSP", "kind": "ca", "port": 7054},
    {"id": "ca_org2", "name": "ca_org2", "org": "Org2MSP", "kind": "ca", "port": 8054},
    {"id": "ca_orderer", "name": "ca_orderer", "org": "OrdererMSP", "kind": "ca", "port": 9054},
]


def _now():
    return datetime.now(timezone.utc).isoformat()


class FabricGateway:
    BATCH = 20

    def __init__(self, db: DB, settings):
        self.db = db
        self.samples = settings.fabric_samples_dir
        self.channel = settings.fabric_channel
        self.cc = settings.fabric_chaincode
        self.policy = settings.fabric_policy
        tn = os.path.join(self.samples, "test-network")
        org = os.path.join(tn, "organizations")
        self.orderer_ca = os.path.join(org, "ordererOrganizations/example.com/tlsca/tlsca.example.com-cert.pem")
        self.org_ca = {
            1: os.path.join(org, "peerOrganizations/org1.example.com/tlsca/tlsca.org1.example.com-cert.pem"),
            2: os.path.join(org, "peerOrganizations/org2.example.com/tlsca/tlsca.org2.example.com-cert.pem"),
        }
        self.org_msp = {
            1: os.path.join(org, "peerOrganizations/org1.example.com/users/Admin@org1.example.com/msp"),
            2: os.path.join(org, "peerOrganizations/org2.example.com/users/Admin@org2.example.com/msp"),
        }
        self.peer_bin = os.path.join(self.samples, "bin", "peer")
        self._cache: dict = {}
        self._stop = threading.Event()
        self._wake = threading.Event()
        self.last_error = ""

    # ------------------------------------------------------------ environnement
    def available(self) -> tuple[bool, str]:
        if not (os.path.isfile(self.peer_bin) or shutil.which("peer")):
            return False, f"binaire `peer` introuvable ({self.peer_bin})"
        if not os.path.isfile(self.org_ca[1]):
            return False, "certificats MSP introuvables : réseau test-network non démarré"
        return True, ""

    def _env(self, org: int = 1) -> dict:
        env = dict(os.environ)
        env.update({
            "PATH": os.path.join(self.samples, "bin") + os.pathsep + os.environ.get("PATH", ""),
            "FABRIC_CFG_PATH": os.path.join(self.samples, "config"),
            "CORE_PEER_TLS_ENABLED": "true",
            "CORE_PEER_LOCALMSPID": f"Org{org}MSP",
            "CORE_PEER_TLS_ROOTCERT_FILE": self.org_ca[org],
            "CORE_PEER_MSPCONFIGPATH": self.org_msp[org],
            "CORE_PEER_ADDRESS": "localhost:7051" if org == 1 else "localhost:9051",
        })
        return env

    def _peer(self, args: list[str], org: int = 1, timeout: int = 40) -> dict:
        t0 = time.perf_counter()
        cmd = ["peer"] + args
        try:
            r = subprocess.run(cmd, env=self._env(org), capture_output=True, text=True, timeout=timeout)
            out = {"ok": r.returncode == 0, "stdout": r.stdout.strip(), "stderr": r.stderr.strip()}
        except (OSError, subprocess.TimeoutExpired) as e:
            out = {"ok": False, "stdout": "", "stderr": str(e)}
        out["ms"] = round((time.perf_counter() - t0) * 1000)
        out["cmd"] = " ".join(a if len(a) < 90 else a[:87] + "…" for a in cmd)
        return out

    def _invoke(self, fn: str, args: list[str]) -> dict:
        call = json.dumps({"function": fn, "Args": args})
        r = self._peer(["chaincode", "invoke", "-o", "localhost:7050", "--ordererTLSHostnameOverride",
                        "orderer.example.com", "--tls", "--cafile", self.orderer_ca, "-C", self.channel,
                        "-n", self.cc, "--peerAddresses", "localhost:7051", "--tlsRootCertFiles", self.org_ca[1],
                        "--peerAddresses", "localhost:9051", "--tlsRootCertFiles", self.org_ca[2],
                        "--waitForEvent", "-c", call])
        txt = r["stderr"] + "\n" + r["stdout"]
        m = re.search(r"txid \[([0-9a-f]{64})\]", txt)
        r["tx_id"] = m.group(1) if m else None
        if r["ok"] and "status:200" not in txt.replace(" ", "") and "VALID" not in txt:
            # `peer` renvoie 0 aussi quand le chaincode a refusé : on exige status:200
            r["ok"] = "Chaincode invoke successful" in txt
        return r

    def _query(self, fn: str, args: list[str], org: int = 1) -> dict:
        return self._peer(["chaincode", "query", "-C", self.channel, "-n", self.cc,
                           "-c", json.dumps({"function": fn, "Args": args})], org=org)

    def channel_height(self) -> int | None:
        r = self._peer(["channel", "getinfo", "-c", self.channel], timeout=15)
        m = re.search(r'"height":(\d+)', r["stdout"] + r["stderr"])
        return int(m.group(1)) if m else None

    # ------------------------------------------------------------------ état
    def _docker_components(self) -> dict:
        if not shutil.which("docker"):
            return {"_docker": False}
        try:
            r = subprocess.run(["docker", "ps", "-a", "--format", "{{.Names}}|{{.Status}}|{{.Image}}"],
                               capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            return {"_docker": False}
        out = {"_docker": r.returncode == 0, "_chaincode": []}
        for line in r.stdout.splitlines():
            parts = line.split("|")
            if len(parts) < 3:
                continue
            name, status, image = parts
            out[name] = {"status": status, "image": image, "running": status.startswith("Up")}
            if name.startswith("dev-peer") and self.cc in name:
                out["_chaincode"].append({"name": name, "status": status, "running": status.startswith("Up")})
        return out

    def status(self, force: bool = False) -> dict:
        c = self._cache.get("status")
        if c and not force and time.time() - c[0] < 10:
            return c[1]
        ok, reason = self.available()
        dock = self._docker_components()
        comps = []
        for comp in COMPONENTS:
            d = dock.get(comp["name"])
            state = ("running" if d and d["running"] else "stopped" if d else "absent") if dock.get("_docker") \
                else "unknown"
            comps.append({**comp, "state": state, "image": (d or {}).get("image"), "detail": (d or {}).get("status")})
        height, committed = None, None
        if ok:
            height = self.channel_height()
            r = self._peer(["lifecycle", "chaincode", "querycommitted", "-C", self.channel, "-n", self.cc],
                           timeout=15)
            if r["ok"]:
                m = re.search(r"Version: ([^,]+), Sequence: (\d+).*Approvals: \[(.*)\]", r["stdout"])
                committed = {"version": m.group(1), "sequence": int(m.group(2)), "approvals": m.group(3)} if m \
                    else {"raw": r["stdout"][:300]}
            else:
                self.last_error = r["stderr"][-400:]
        online = bool(ok and height is not None)
        s = {"available": online, "reason": reason if not ok else ("" if online else
             "le canal ne répond pas : réseau arrêté ou certificats d'une ancienne installation"),
             "channel": self.channel, "chaincode": self.cc, "policy": self.policy,
             "channel_height": height, "committed": committed, "components": comps,
             "chaincode_containers": dock.get("_chaincode", []), "docker": bool(dock.get("_docker")),
             "orgs": [{"msp": "Org1MSP", "peers": ["peer0.org1.example.com:7051"]},
                      {"msp": "Org2MSP", "peers": ["peer0.org2.example.com:9051"]},
                      {"msp": "OrdererMSP", "peers": ["orderer.example.com:7050"]}],
             "last_error": self.last_error, "checked_at": _now()}
        self._cache["status"] = (time.time(), s)
        return s

    # ------------------------------------------------------ file d'ancrage
    def enqueue(self, event_ids: list[str]):
        if not event_ids:
            return
        self.db.executemany("INSERT OR IGNORE INTO fabric_anchors (event_id, status, submitted_at, attempts) "
                            "VALUES (?, 'pending', ?, 0)", [(e, _now()) for e in event_ids])
        self._wake.set()

    def start(self):
        threading.Thread(target=self._worker, daemon=True, name="fabric-anchor").start()

    def stop(self):
        self._stop.set()
        self._wake.set()

    def _worker(self):
        while not self._stop.is_set():
            self._wake.wait(timeout=5)
            self._wake.clear()
            try:
                self.flush_once()
            except Exception as e:  # le thread ne doit jamais mourir
                self.last_error = str(e)

    def flush_once(self) -> dict:
        ok, reason = self.available()
        if not ok:
            return {"sent": 0, "reason": reason}
        rows = self.db.query(
            "SELECT a.event_id, e.event_type, e.ts, e.source, e.payload_hash FROM fabric_anchors a "
            "JOIN ledger_events e ON e.event_id = a.event_id "
            "WHERE a.status='pending' OR (a.status='error' AND a.attempts < 5) ORDER BY a.submitted_at LIMIT ?",
            (self.BATCH,))
        if not rows:
            return {"sent": 0}
        batch = [{"eventId": r["event_id"], "eventType": r["event_type"], "ts": str(r["ts"]),
                  "source": r["source"], "payloadHash": r["payload_hash"]} for r in rows]
        res = self._invoke("RecordBatch", [json.dumps(batch, separators=(",", ":"))])
        ids = [r["event_id"] for r in rows]
        if res["ok"] and res["tx_id"]:
            h = self.channel_height()
            self.db.executemany("UPDATE fabric_anchors SET status='committed', tx_id=?, channel_height=?, "
                                "committed_at=?, error=NULL WHERE event_id=?",
                                [(res["tx_id"], h, _now(), i) for i in ids])
            self.db.executemany("UPDATE ledger_events SET tx_id=? WHERE event_id=?", [(res["tx_id"], i) for i in ids])
            return {"sent": len(ids), "tx_id": res["tx_id"]}
        self.last_error = (res["stderr"] or res["stdout"])[-400:]
        self.db.executemany("UPDATE fabric_anchors SET status='error', attempts=attempts+1, error=? WHERE event_id=?",
                            [(self.last_error, i) for i in ids])
        return {"sent": 0, "error": self.last_error}

    # ------------------------------------------------------- vérification
    def verify_event(self, event_id: str, recomputed: str | None) -> dict:
        a = self.db.one("SELECT * FROM fabric_anchors WHERE event_id=?", (event_id,))
        if not a:
            return {"state": "not_anchored", "note": "type d'événement conservé dans la chaîne locale uniquement"}
        if a["status"] != "committed":
            ok, reason = self.available()
            return {"state": "pending" if ok else "unavailable", "tx_id": None, "attempts": a["attempts"],
                    "error": a["error"] or reason}
        r = self._query("GetEvent", [event_id])
        if not r["ok"]:
            return {"state": "unavailable", "tx_id": a["tx_id"], "error": r["stderr"][-300:]}
        try:
            onchain = json.loads(r["stdout"])
        except json.JSONDecodeError:
            return {"state": "unavailable", "tx_id": a["tx_id"], "error": "réponse du chaincode illisible"}
        same = onchain.get("payloadHash") == recomputed
        return {"state": "ok" if same else "mismatch", "tx_id": onchain.get("txId") or a["tx_id"],
                "onchain_hash": onchain.get("payloadHash"), "tx_timestamp": onchain.get("txTimestamp"),
                "submitter": onchain.get("submitter"), "channel_height": a["channel_height"]}

    def history(self, event_id: str) -> dict:
        r = self._query("GetHistory", [event_id])
        try:
            return {"ok": r["ok"], "history": json.loads(r["stdout"]) if r["ok"] else [], "error": r["stderr"][-300:]}
        except json.JSONDecodeError:
            return {"ok": False, "history": [], "error": "réponse illisible"}

    # ---------------------------------------------- preuve de fonctionnement
    def proof(self) -> dict:
        """Aller-retour complet sur le réseau : transaction (Org1 + Org2 endossent) puis requête
        sur chaque organisation. Résultat horodaté et conservé (table fabric_proofs)."""
        import hashlib
        steps = []
        ok, reason = self.available()
        if not ok:
            steps.append({"step": "Pré-requis", "ok": False, "out": reason})
            return self._save_proof(False, steps)
        h0 = self.channel_height()
        steps.append({"step": "Hauteur du canal", "ok": h0 is not None, "out": f"{self.channel} : {h0} blocs"})
        eid = f"proof-{uuid.uuid4().hex[:12]}"
        body = json.dumps({"event_id": eid, "event_type": "fabric_proof", "ts": _now()}, sort_keys=True)
        digest = hashlib.sha256(body.encode()).hexdigest()
        steps.append({"step": "SHA-256 du contenu de test", "ok": True, "out": digest})
        inv = self._invoke("RecordEvent", [eid, "fabric_proof", _now(), "nexus-proof", digest])
        steps.append({"step": "Transaction RecordEvent (endossement Org1 + Org2)", "ok": inv["ok"],
                      "out": (f"txid {inv['tx_id']}" if inv["tx_id"] else (inv["stderr"] or inv["stdout"])[-300:]),
                      "cmd": inv["cmd"], "ms": inv["ms"]})
        for org in (1, 2):
            q = self._query("GetEvent", [eid], org=org)
            same = False
            try:
                same = json.loads(q["stdout"]).get("payloadHash") == digest
            except json.JSONDecodeError:
                pass
            steps.append({"step": f"Requête GetEvent depuis Org{org}", "ok": q["ok"] and same,
                          "out": (q["stdout"] or q["stderr"])[-300:], "ms": q["ms"]})
        h1 = self.channel_height()
        steps.append({"step": "Nouveau bloc", "ok": bool(h0 is not None and h1 is not None and h1 > h0),
                      "out": f"{h0} → {h1}"})
        return self._save_proof(all(s["ok"] for s in steps), steps, tx_id=inv.get("tx_id"))

    def _save_proof(self, ok, steps, tx_id=None):
        ts = _now()
        self.db.execute("INSERT INTO fabric_proofs (ts, ok, steps) VALUES (?,?,?)", (ts, int(ok), dumps(steps)))
        return {"ok": ok, "ts": ts, "tx_id": tx_id, "steps": steps}

    def proofs(self, limit=10):
        rows = self.db.query("SELECT * FROM fabric_proofs ORDER BY id DESC LIMIT ?", (limit,))
        for r in rows:
            r["steps"] = json.loads(r["steps"])
        return rows
