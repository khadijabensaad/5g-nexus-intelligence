"""Ateliers 9–12 — Déploiement : Docker (inventaire réel), plan de déploiement, Cloud / Edge.

On distingue clairement :
  * le déploiement de l'APPLICATION 5G Nexus (Docker Compose ou systemd) ;
  * le déploiement du RÉSEAU 5G (Open5GS, MongoDB, UERANSIM) : VM du laboratoire ;
  * les services complémentaires (Fabric : conteneurs ; Edge : conteneur ou processus).
Les mesures Edge viennent du collecteur ; le modèle comparatif est une simulation étiquetée.
"""
from __future__ import annotations

import json
import shutil
import subprocess

GROUPS = [("fabric", ("peer0.", "orderer.", "ca_", "dev-peer", "couchdb")), ("nexus", ("nexus", "5g-nexus")),
          ("edge", ("edge",)), ("5g", ("open5gs", "amf", "smf", "upf", "nrf", "ueransim", "mongo"))]

PLAN = [
    {"component": "Open5GS (AMF, SMF, UPF, NRF…)", "where": "VM1 192.168.163.129", "how": "paquets + systemd",
     "container": "possible (image docker_open5gs) ; non retenu dans le laboratoire",
     "why": "l'UPF a besoin de l'interface TUN ogstun et du routage de la VM", "owner": "Étudiant A"},
    {"component": "MongoDB", "where": "VM1", "how": "service mongod", "container": "possible",
     "why": "base des abonnés lue par l'UDR / la WebUI", "owner": "Étudiant A"},
    {"component": "UERANSIM (gNB + UE)", "where": "VM2 192.168.163.128", "how": "processus nr-gnb / nr-ue",
     "container": "possible en mode privilégié (TUN)", "why": "crée uesimtun0 ; plus simple à observer en VM",
     "owner": "Étudiant B"},
    {"component": "5G Nexus (backend + interface)", "where": "VM Ubuntu ou Windows", "how": "systemd ou Docker Compose",
     "container": "oui : docker-compose.yml", "why": "application sans contrainte réseau particulière",
     "owner": "Étudiante C"},
    {"component": "Collecteurs", "where": "VM1 et VM2", "how": "python3 (bibliothèque standard)",
     "container": "non : doivent lire les logs et uesimtun0 de la VM", "why": "mesure au plus près du réseau",
     "owner": "Étudiante C"},
    {"component": "Hyperledger Fabric", "where": "VM Ubuntu du backend", "how": "conteneurs (test-network)",
     "container": "oui : 6 conteneurs + chaincode", "why": "déploiement officiel Fabric", "owner": "Étudiante C"},
    {"component": "Service Edge", "where": "VM2 (près du gNB)", "how": "conteneur nexus-edge ou python3",
     "container": "oui : deploy/edge/compose.edge.yml", "why": "mesurer le gain de latence", "owner": "Équipe"},
    {"component": "Kubernetes", "where": "—", "how": "non déployé", "container": "—",
     "why": "hors périmètre de cette version", "owner": "Étudiant A"},
]


def _run(args, timeout=8):
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return r.returncode == 0, r.stdout, r.stderr
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, "", str(e)


def _jsonl(out):
    rows = []
    for line in out.splitlines():
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return rows


class InfraService:
    def __init__(self, hub):
        self.hub = hub
        self._avail = (0.0, False, "")

    def docker_available(self) -> tuple[bool, str]:
        """Test léger et mis en cache 30 s : le démon répond-il ?"""
        import time
        t, ok, why = self._avail
        if time.time() - t < 30:
            return ok, why
        if not shutil.which("docker"):
            ok, why = False, "CLI docker absente"
        else:
            ok, _, err = _run(["docker", "ps", "-q"], timeout=5)
            why = "" if ok else (err.strip().splitlines() or ["démon injoignable"])[0][:160]
        self._avail = (time.time(), ok, why)
        return ok, why

    def k8s_available(self) -> tuple[bool, str]:
        """Kubernetes est « déployé » seulement si un cluster répond (la présence de kubectl ne suffit pas :
        Docker Desktop l'installe sans cluster actif). Résultat mis en cache 30 s."""
        import time
        t, ok, why = getattr(self, "_k8s", (0.0, False, ""))
        if time.time() - t < 30:
            return ok, why
        if not shutil.which("kubectl"):
            ok, why = False, "kubectl absent"
        else:
            ok, out, err = _run(["kubectl", "get", "nodes", "-o", "name", "--request-timeout=3s"], timeout=6)
            n = len([x for x in out.splitlines() if x.strip()])
            ok = ok and n > 0
            why = f"{n} nœud(s) joignable(s)" if ok else "kubectl présent, aucun cluster joignable"
        self._k8s = (time.time(), ok, why)
        return ok, why

    def docker(self) -> dict:
        if not shutil.which("docker"):
            return {"available": False, "reason": "CLI docker absente sur la machine du backend", "containers": []}
        ok, out, err = _run(["docker", "ps", "-a", "--format", "{{json .}}"])
        if not ok:
            return {"available": False, "reason": (err or "démon Docker injoignable").strip()[:200], "containers": []}
        stats = {s.get("Name"): s for s in _jsonl(_run(["docker", "stats", "--no-stream", "--format", "{{json .}}"],
                                                       timeout=15)[1])}
        cont = []
        for c in _jsonl(out):
            name = c.get("Names", "")
            grp = next((g for g, keys in GROUPS if any(k in name for k in keys)), "autre")
            st = stats.get(name, {})
            cont.append({"name": name, "image": c.get("Image"), "state": c.get("State"), "status": c.get("Status"),
                         "ports": c.get("Ports"), "networks": c.get("Networks"), "mounts": c.get("Mounts"),
                         "group": grp, "cpu": st.get("CPUPerc"), "mem": st.get("MemUsage"),
                         "mem_pct": st.get("MemPerc")})
        images = _jsonl(_run(["docker", "images", "--format", "{{json .}}"])[1])
        nets = _jsonl(_run(["docker", "network", "ls", "--format", "{{json .}}"])[1])
        vols = _jsonl(_run(["docker", "volume", "ls", "--format", "{{json .}}"])[1])
        return {"available": True, "containers": cont,
                "images": [{"repo": i.get("Repository"), "tag": i.get("Tag"), "size": i.get("Size")} for i in images][:40],
                "networks": [{"name": n.get("Name"), "driver": n.get("Driver")} for n in nets],
                "volumes": [{"name": v.get("Name"), "driver": v.get("Driver")} for v in vols][:40]}

    def logs(self, name: str, tail: int = 40) -> dict:
        if not shutil.which("docker"):
            return {"ok": False, "lines": []}
        ok, out, err = _run(["docker", "logs", "--tail", str(int(tail)), name])
        return {"ok": ok, "lines": (out + err).splitlines()[-tail:]}

    def plan(self):
        return PLAN

    # ------------------------------------------------------------- Edge
    def edge_measured(self) -> dict:
        rows = self.hub.db.query("SELECT ts, edge_rtt_ms, central_rtt_ms FROM edge_measures ORDER BY id DESC LIMIT 500")
        e = [r["edge_rtt_ms"] for r in rows if r["edge_rtt_ms"] is not None]
        c = [r["central_rtt_ms"] for r in rows if r["central_rtt_ms"] is not None]

        def st(v):
            if not v:
                return None
            s = sorted(v)
            return {"n": len(v), "mean": round(sum(v) / len(v), 2), "p95": round(s[int(0.95 * (len(s) - 1))], 2)}
        return {"edge": st(e), "central": st(c), "last": rows[0]["ts"] if rows else None,
                "series": [{"ts": r["ts"], "edge": r["edge_rtt_ms"], "central": r["central_rtt_ms"]}
                           for r in reversed(rows[:120])],
                "origin": "mesures du collecteur (ping depuis uesimtunX)"}

    @staticmethod
    def edge_model(radio_ms=4.0, backhaul_ms=2.0, wan_ms=18.0, proc_ms=6.0, capacity_rps=400.0,
                   req_kb=50.0) -> dict:
        """Modèle SIMULÉ (étiqueté) : temps de réponse = réseau aller-retour + attente M/M/1 + traitement.
        Central : UE → gNB → cœur → WAN → cloud. Edge : UE → gNB → nœud Edge local."""
        pts = []
        for rate in range(20, int(capacity_rps * 0.95), max(10, int(capacity_rps / 20))):
            rho = rate / capacity_rps
            wait = proc_ms * rho / (1 - rho)
            central = 2 * (radio_ms + backhaul_ms + wan_ms) + proc_ms + wait
            edge = 2 * (radio_ms + 0.5) + proc_ms + wait
            load = rate * req_kb * 8 / 1000        # Mbit/s transportés vers le cloud
            pts.append({"rate": rate, "central_ms": round(central, 2), "edge_ms": round(edge, 2),
                        "wan_mbps": round(load, 1)})
        mid = pts[len(pts) // 2]
        return {"points": pts, "summary": {"rate": mid["rate"], "central_ms": mid["central_ms"],
                                           "edge_ms": mid["edge_ms"],
                                           "gain_pct": round(100 * (1 - mid["edge_ms"] / mid["central_ms"]), 1),
                                           "wan_saved_mbps": mid["wan_mbps"]},
                "params": {"radio_ms": radio_ms, "backhaul_ms": backhaul_ms, "wan_ms": wan_ms, "proc_ms": proc_ms,
                           "capacity_rps": capacity_rps, "req_kb": req_kb},
                "origin": "modèle simulé (hypothèses affichées), pas une mesure"}