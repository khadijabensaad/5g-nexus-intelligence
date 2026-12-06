"""Atelier 27 — Laboratoire de cybersécurité 5G (environnement SIMULÉ et isolé).

Tout ce module est une simulation identifiée comme telle : aucun paquet réel n'est émis.
Il réutilise le simulateur radio/trafic du jumeau (NetworkSimulator) et ajoute :
  * un plan utilisateur simplifié autour de l'UPF (capacité en Mbit/s et en kpaquets/s) ;
  * un moteur de filtrage : contrôle anti-usurpation, ACL abonnés, ACL de flux par slice,
    firewall à règles ordonnées (allow / deny / limit) ;
  * trois scénarios : DoS/DDoS contrôlé, usurpation d'adresse (spoofing), UE non autorisé ;
  * des journaux par composant (AMF, AUSF/UDM, UPF, FW) et des moniteurs à règles.

La détection IA est injectée (`scorer`) : c'est le modèle d'anomalies du backend (atelier 25).
"""
from __future__ import annotations

import copy
import ipaddress
import math

import numpy as np
import pandas as pd

from .simulator import NetworkSimulator

UE_POOL = "10.45.0.0/16"
UPF_N6_GW = "10.45.0.1"          # passerelle ogstun du laboratoire (topology_lab_real.json)
DN_SERVER = "203.0.113.10"       # serveur applicatif du réseau de données (adresse de documentation RFC 5737)
IOT_SERVER = "203.0.113.20"      # serveur MQTT/CoAP des objets mMTC (adresse de documentation)
GNB_IP = "192.168.163.128"       # VM2 UERANSIM
CORE_IP = "192.168.163.129"      # VM1 Open5GS
ROGUE_IMSI = "999700000000099"

SCENARIOS = {
    "dos": {
        "title": "DoS / DDoS contrôlé",
        "attack": "Des UE de test envoient un flot UDP de petits paquets vers le plan utilisateur.",
        "vulnerability": "L'UPF a une capacité de traitement finie (paquets/s) partagée par tous les abonnés.",
        "initial": "12 UE légitimes, 3 UE de test « attaquants » enregistrés, UPF 800 Mbit/s et 90 kpaquets/s.",
        "watch": ["latency", "loss", "cpu", "suspicious"],
    },
    "spoofing": {
        "title": "Usurpation d'adresse IP (spoofing)",
        "attack": "Un UE forge l'adresse source d'un autre abonné : les réponses du serveur inondent la victime.",
        "vulnerability": "Sans contrôle, l'UPF ne vérifie pas que la source correspond à l'adresse de la session PDU.",
        "initial": "12 UE légitimes ; ue-010 usurpe l'adresse de ue-003 vers un serveur du réseau de données.",
        "watch": ["latency", "throughput", "suspicious"],
    },
    "intrusion": {
        "title": "Tentative d'intrusion d'un UE non autorisé",
        "attack": f"Un terminal avec un IMSI absent de l'UDM ({ROGUE_IMSI}) répète des demandes d'enregistrement.",
        "vulnerability": "Chaque tentative mobilise l'AMF, l'AUSF et l'UDM avant d'être rejetée.",
        "initial": "12 UE légitimes enregistrés ; un terminal inconnu attaché au gNB-2.",
        "watch": ["cpu", "alerts", "suspicious"],
    },
}

CATEGORIES = {
    "normal": "Comportement normal",
    "congestion": "Congestion",
    "latency": "Anomalie de latence",
    "dos_suspected": "Suspicion de DoS",
    "upf_overload": "Surcharge UPF",
    "packet_loss": "Perte de paquets",
    "unclassified": "Événement de sécurité non classifié",
}
_TYPE2CAT = {"ddos_flood": "dos_suspected", "latency_spike": "latency", "upf_overload": "upf_overload",
             "packet_loss_burst": "packet_loss"}


def categorize(predicted_type: str, score: float, threshold: float, cell_load: float = 0.0,
               confidence: float | None = None, metrics: dict | None = None) -> str:
    """Score IA + type prédit -> l'une des 7 catégories. Jamais « attaque confirmée ».

    1. score < seuil : normal (ou congestion si la cellule est chargée) ;
    2. type du classifieur s'il est assez sûr (confiance >= 0,5) ;
    3. sinon, règles d'interprétation explicites sur les mesures (CPU, pertes, latence) ;
    4. sinon : événement non classifié."""
    if score is None or (isinstance(score, float) and math.isnan(score)) or score < threshold:
        return "congestion" if cell_load >= 0.85 else "normal"
    cat = _TYPE2CAT.get(str(predicted_type)) if (confidence is None or confidence >= 0.5) else None
    if cat is None and metrics:
        if (metrics.get("cpu_pct") or 0) >= 90:
            cat = "upf_overload"
        elif (metrics.get("packet_loss_pct") or 0) >= 5:
            cat = "packet_loss"
        elif (metrics.get("latency_ratio") or 0) >= 3:
            cat = "latency"
    return cat or "unclassified"


# ======================================================================= règles
def base_ruleset(n_ue: int = 12) -> dict:
    """Configuration de départ du laboratoire : règles explicites, politique par défaut « allow »."""
    return {
        "default_policy": "allow",
        "anti_spoofing": False,
        "firewall": [
            {"id": "FW-1", "enabled": True, "action": "allow", "proto": "sctp", "src": f"{GNB_IP}/32",
             "dst": f"{CORE_IP}/32", "dport": 38412, "limit_pps": None, "comment": "N2 : NGAP gNB → AMF", "origin": "base"},
            {"id": "FW-2", "enabled": True, "action": "allow", "proto": "udp", "src": f"{GNB_IP}/32",
             "dst": f"{CORE_IP}/32", "dport": 2152, "limit_pps": None, "comment": "N3 : GTP-U gNB → UPF", "origin": "base"},
            {"id": "FW-3", "enabled": True, "action": "allow", "proto": "udp", "src": "127.0.0.0/8",
             "dst": "127.0.0.0/8", "dport": 8805, "limit_pps": None, "comment": "N4 : PFCP SMF ↔ UPF", "origin": "base"},
            {"id": "FW-4", "enabled": True, "action": "allow", "proto": "any", "src": UE_POOL,
             "dst": "any", "dport": None, "limit_pps": None, "comment": "N6 : trafic des UE vers Internet", "origin": "base"},
        ],
        "acl": {
            "subscribers": [{"imsi": f"999700000000{i + 1:03d}", "status": "authorized"} for i in range(n_ue + 3)],
            "unknown_imsi": "reject",
            "registration_limit_per_min": None,
            "slice_flows": [
                {"slice": "eMBB", "allow": "any"},
                {"slice": "URLLC", "allow": "any"},
                {"slice": "mMTC", "allow": f"{IOT_SERVER}/32:1883,5683"},
            ],
        },
    }


def _in(ip: str, cidr: str) -> bool:
    if cidr in (None, "", "any"):
        return True
    try:
        return ipaddress.ip_address(ip) in ipaddress.ip_network(cidr, strict=False)
    except ValueError:
        return False


def evaluate(packet: dict, ruleset: dict) -> dict:
    """Décision pour UN paquet (ou un flux agrégé). Ordre : anti-usurpation → ACL abonné →
    ACL de flux par slice → firewall (première règle qui correspond) → politique par défaut."""
    src, dst = packet.get("src", ""), packet.get("dst", "")
    proto, dport = (packet.get("proto") or "any").lower(), packet.get("dport")
    if ruleset.get("anti_spoofing") and packet.get("session_ip") and src != packet["session_ip"]:
        return {"verdict": "deny", "rule": "ANTI-SPOOF",
                "reason": f"source {src} ≠ adresse de session {packet['session_ip']}"}
    imsi = packet.get("imsi")
    if imsi:
        subs = {s["imsi"]: s["status"] for s in ruleset["acl"]["subscribers"]}
        st = subs.get(imsi)
        if st == "blocked":
            return {"verdict": "deny", "rule": "ACL-SUB", "reason": f"IMSI {mask_imsi(imsi)} bloqué"}
        if st is None and ruleset["acl"].get("unknown_imsi") == "reject":
            return {"verdict": "deny", "rule": "ACL-UDM", "reason": "IMSI inconnu de l'UDM"}
    sl = packet.get("slice")
    if sl:
        for f in ruleset["acl"].get("slice_flows", []):
            if f["slice"] == sl and f["allow"] != "any":
                net, _, ports = f["allow"].partition(":")
                okp = not ports or (dport is not None and str(dport) in ports.split(","))
                if not (_in(dst, net) and okp):
                    return {"verdict": "deny", "rule": f"ACL-{sl}", "reason": f"flux non autorisé pour la slice {sl}"}
    for r in ruleset["firewall"]:
        if not r.get("enabled", True):
            continue
        if r["proto"] not in ("any", proto):
            continue
        if not (_in(src, r["src"]) and _in(dst, r["dst"])):
            continue
        if r.get("dport") and dport != r["dport"]:
            continue
        return {"verdict": r["action"], "rule": r["id"], "limit_pps": r.get("limit_pps"),
                "reason": r.get("comment", "")}
    return {"verdict": ruleset.get("default_policy", "allow"), "rule": "DEFAULT", "reason": "politique par défaut"}


def mask_imsi(imsi: str) -> str:
    return imsi[:5] + "•••••" + imsi[-3:] if imsi and len(imsi) > 8 else imsi


def validate_rule(r: dict) -> list[str]:
    errs = []
    if r.get("action") not in ("allow", "deny", "limit"):
        errs.append("action : allow, deny ou limit")
    if r.get("proto") not in ("any", "tcp", "udp", "icmp", "sctp"):
        errs.append("protocole : any, tcp, udp, icmp ou sctp")
    for k in ("src", "dst"):
        v = r.get(k) or "any"
        if v != "any":
            try:
                ipaddress.ip_network(v, strict=False)
            except ValueError:
                errs.append(f"{k} : adresse ou réseau CIDR invalide")
    if r.get("dport") not in (None, ""):
        try:
            if not 0 < int(r["dport"]) < 65536:
                raise ValueError
        except (TypeError, ValueError):
            errs.append("port : 1 à 65535")
    if r.get("action") == "limit" and not r.get("limit_pps"):
        errs.append("limit : indiquer un plafond en paquets/s")
    return errs


def to_nftables(ruleset: dict, iface: str = "ogstun") -> str:
    """Traduction pour la VM Open5GS (nftables). Jamais appliqué par le backend :
    l'opérateur relit, applique, et peut revenir en arrière."""
    L = ["#!/usr/sbin/nft -f", "# 5G Nexus — règles générées pour le laboratoire (VM1 Open5GS)",
         "# Appliquer : sudo nft -f nexus_fw.nft     Retour arrière : sudo nft delete table inet nexus_fw",
         "table inet nexus_fw {", "  chain forward {",
         f"    type filter hook forward priority 0; policy {'accept' if ruleset.get('default_policy') == 'allow' else 'drop'};"]
    if ruleset.get("anti_spoofing"):
        L.append(f'    iifname "{iface}" fib saddr . iif oif missing drop comment "ANTI-SPOOF (uRPF)"')
    for r in ruleset["firewall"]:
        if not r.get("enabled", True):
            continue
        m = []
        if r["proto"] != "any":
            m.append(f"meta l4proto {r['proto']}")
        if r["src"] not in ("any", None):
            m.append(f"ip saddr {r['src']}")
        if r["dst"] not in ("any", None):
            m.append(f"ip daddr {r['dst']}")
        if r.get("dport") and r["proto"] in ("tcp", "udp", "sctp"):
            m.append(f"{r['proto']} dport {r['dport']}")
        act = {"allow": "accept", "deny": "drop"}.get(r["action"])
        if r["action"] == "limit":
            L.append(f"    {' '.join(m)} limit rate over {int(r['limit_pps'])}/second drop comment \"{r['id']}\"")
        else:
            L.append(f"    {' '.join(m)} {act} comment \"{r['id']}\"")
    L += ["  }", "}"]
    blocked = [s["imsi"] for s in ruleset["acl"]["subscribers"] if s["status"] == "blocked"]
    if blocked:
        L.append("# ACL abonnés : retirer ces IMSI de la base Open5GS (WebUI ou open5gs-dbctl remove <imsi>)")
        L += [f"#   {i}" for i in blocked]
    return "\n".join(L) + "\n"


# ================================================================== simulation
class LabRun:
    """Une expérience : référence -> attaque -> (détection) -> protection -> mesure après."""
    UPF_MBPS = 800.0
    UPF_KPPS = 120.0

    def __init__(self, scenario: str, ruleset: dict, scorer, seed: int = 7, n_ue: int = 12,
                 intensity: float = 1.0, baseline_s: int = 20, attack_s: int = 40, after_s: int = 40):
        if scenario not in SCENARIOS:
            raise ValueError(f"scénario inconnu : {scenario}")
        self.scenario, self.scorer, self.intensity = scenario, scorer, float(intensity)
        self.ruleset = copy.deepcopy(ruleset)
        self.n_legit = n_ue
        self.sim = NetworkSimulator(n_ue=n_ue + 3, seed=seed, scenario_id=f"seclab-{scenario}",
                                    source="security_lab", load_factor=1.0, speed_factor=0.6)
        self.ip = {self.sim.ue_ids[i]: f"10.45.0.{i + 2}" for i in range(self.sim.n_ue)}
        self.attackers = [self.sim.ue_ids[i] for i in range(n_ue, n_ue + 3)] if scenario == "dos" \
            else [self.sim.ue_ids[n_ue]]
        self.victim = self.sim.ue_ids[2]
        self.baseline_s, self.attack_s, self.after_s = baseline_s, attack_s, after_s
        self.t = 0
        self.phase = "baseline"
        self.series: list[dict] = []
        self.logs: list[dict] = []
        self.detections: list[dict] = []
        self.flags: dict[str, list[int]] = {}
        self.rule_hits: dict[str, int] = {}
        self._last_log: dict[str, int] = {}
        self.first_detection_t: int | None = None

    # ---------------------------------------------------------------- utils
    def _log(self, component, level, msg, key=None, every=8):
        k = key or msg
        if k in self._last_log and self.t - self._last_log[k] < every:
            return
        self._last_log[k] = self.t
        self.logs.append({"t": self.t, "phase": self.phase, "component": component, "level": level,
                          "message": msg, "origin": "simulation"})

    def _attack_on(self):
        return self.phase in ("attack", "mitigated")

    # ------------------------------------------------------------- un pas
    def step(self) -> dict:
        row = self.sim.step()
        df = pd.DataFrame(row)
        legit_mask = ~df["ue_id"].isin(self.attackers if self.scenario != "intrusion" else [])
        if self.scenario == "intrusion":   # le terminal inconnu n'a pas de session : il n'a pas de trafic utile
            legit_mask = ~df["ue_id"].isin(self.attackers)
        # attaquants hors phase d'attaque : trafic ordinaire très faible
        att = df["ue_id"].isin(self.attackers)
        df.loc[att, "demand_mbps"] = df.loc[att, "demand_mbps"] * 0.2
        df.loc[att, "throughput_mbps"] = df.loc[att, "throughput_mbps"] * 0.2

        flows = []
        for r in df.itertuples():
            if self.scenario == "intrusion" and r.ue_id in self.attackers:
                continue
            mb = float(r.demand_mbps)
            iot = r.slice_type == "mMTC"
            flows.append({"ue": r.ue_id, "src": self.ip[r.ue_id], "session_ip": self.ip[r.ue_id],
                          "dst": IOT_SERVER if iot else DN_SERVER, "proto": "tcp", "dport": 1883 if iot else 443,
                          "slice": r.slice_type, "mbps": mb, "kpps": mb * 1e3 / (8 * (300 if iot else 1100)),
                          "kind": "legit"})
        suspicious_offered = 0.0
        rogue_attempts = 0.0
        if self._attack_on():
            k = self.intensity
            if self.scenario == "dos":
                for a in self.attackers:
                    mb = 140.0 * k * np.random.default_rng(self.t).uniform(0.85, 1.15)
                    flows.append({"ue": a, "src": self.ip[a], "session_ip": self.ip[a], "dst": UPF_N6_GW,
                                  "proto": "udp", "dport": 9, "slice": "eMBB", "mbps": mb,
                                  "kpps": mb * 1e3 / (8 * 200), "kind": "attack"})
                    suspicious_offered += mb
            elif self.scenario == "spoofing":
                a = self.attackers[0]
                mb = 60.0 * k
                flows.append({"ue": a, "src": self.ip[self.victim], "session_ip": self.ip[a], "dst": DN_SERVER,
                              "proto": "udp", "dport": 53, "slice": "eMBB", "mbps": mb,
                              "kpps": mb * 1e3 / (8 * 120), "kind": "spoofed"})
                suspicious_offered += mb
            elif self.scenario == "intrusion":
                rogue_attempts = 6.0 * k      # demandes d'enregistrement par seconde
                suspicious_offered = rogue_attempts

        # ---------------- filtrage
        acc_mbps = acc_kpps = drop_kpps = 0.0
        reflected_to_victim = 0.0
        susp_accepted = 0.0
        for f in flows:
            d = evaluate(f, self.ruleset)
            ratio = 1.0
            if d["verdict"] == "deny":
                ratio = 0.0
            elif d["verdict"] == "limit":
                ratio = min(1.0, (d.get("limit_pps") or 0) / max(f["kpps"] * 1000, 1e-6))
            if d["rule"] not in ("DEFAULT", "FW-4") and ratio < 1.0:
                self.rule_hits[d["rule"]] = self.rule_hits.get(d["rule"], 0) + int(f["kpps"] * 1000 * (1 - ratio))
            acc_mbps += f["mbps"] * ratio
            acc_kpps += f["kpps"] * ratio
            drop_kpps += f["kpps"] * (1 - ratio)
            f["ratio"] = ratio
            f["decision"] = d
            if f["kind"] != "legit":
                susp_accepted += f["mbps"] * ratio
            if f["kind"] == "spoofed":
                reflected_to_victim += 3.0 * f["mbps"] * ratio      # amplification des réponses
                if ratio > 0:
                    self._log("UPF", "warning", f"GTP-U : source {f['src']} ≠ adresse de session {f['session_ip']} "
                              f"(UE {f['ue']})", key="spoof", every=6)
                else:
                    self._log("FW", "info", f"ANTI-SPOOF : paquets de {f['ue']} rejetés (source falsifiée)",
                              key="spoofdrop", every=10)
            if f["kind"] == "attack" and ratio < 1.0:
                self._log("FW", "info", f"{d['rule']} : flot UDP de {f['ue']} limité à {ratio:.0%}",
                          key=f"fw-{f['ue']}", every=10)

        # ---------------- plan de contrôle (intrusion)
        rogue_ok = 0.0
        if rogue_attempts:
            d = evaluate({"imsi": ROGUE_IMSI, "src": GNB_IP, "dst": CORE_IP, "proto": "sctp", "dport": 38412},
                         self.ruleset)
            limit = self.ruleset["acl"].get("registration_limit_per_min")
            if d["rule"] == "ACL-SUB":
                rogue_ok = 0.05 * rogue_attempts          # rejet immédiat par l'AMF, sans AUSF/UDM
                self._log("AMF", "info", f"ACL : IMSI {mask_imsi(ROGUE_IMSI)} bloqué avant authentification",
                          key="acl", every=10)
                self.rule_hits["ACL-SUB"] = self.rule_hits.get("ACL-SUB", 0) + int(rogue_attempts)
            else:
                rogue_ok = min(rogue_attempts, limit / 60.0) if limit else rogue_attempts
                self._log("AMF", "info", f"Registration Request SUCI imsi-{mask_imsi(ROGUE_IMSI)} via gNB-2",
                          key="regreq", every=5)
                self._log("UDM", "warning", f"Abonné inconnu : imsi-{mask_imsi(ROGUE_IMSI)} absent de la base",
                          key="udm", every=5)
                self._log("AMF", "warning", "Registration Reject, cause #3 « Illegal UE »", key="rej", every=5)
            susp_accepted = rogue_ok

        # ---------------- effets sur le plan utilisateur
        util = max(acc_mbps / self.UPF_MBPS, (acc_kpps + 0.04 * drop_kpps) / self.UPF_KPPS)
        rho = min(util, 0.97)
        q_add = 3.0 * rho / (1 - rho) if util > 0.6 else 0.0
        loss_add = max(0.0, 1.0 - 1.0 / util) * 100.0 if util > 1.0 else 0.0
        cp_load = rogue_ok * 6.5                      # % CPU par tentative/s traversant AUSF + UDM
        cpu = float(np.clip(max(df["cpu_pct"].iloc[0], 14 + 78 * min(util, 1.1)) + cp_load, 0, 100))
        df["latency_ms"] = df["latency_ms"] + q_add + (12.0 if cpu > 90 else 0.0)
        df["packet_loss_pct"] = np.clip(df["packet_loss_pct"] + loss_add, 0, 100)
        df["throughput_mbps"] = df["throughput_mbps"] * (1 - loss_add / 100)
        df["cpu_pct"] = cpu
        df["mem_pct"] = float(np.clip(df["mem_pct"].iloc[0] + 10 * max(util - 0.8, 0), 0, 100))
        if reflected_to_victim:
            v = df["ue_id"] == self.victim
            df.loc[v, "latency_ms"] += 0.9 * reflected_to_victim
            df.loc[v, "jitter_ms"] += 0.3 * reflected_to_victim
            df.loc[v, "packet_loss_pct"] = np.clip(df.loc[v, "packet_loss_pct"] + 0.25 * reflected_to_victim, 0, 100)
            df.loc[v, "demand_mbps"] += reflected_to_victim
            self._log("UE", "warning", f"{self.victim} reçoit {reflected_to_victim:.0f} Mbit/s non sollicités",
                      key="victim", every=8)
        for f in flows:                     # le débit des attaquants apparaît dans leurs propres mesures
            if f["kind"] == "attack":
                m = df["ue_id"] == f["ue"]
                df.loc[m, "demand_mbps"] = f["mbps"]
                df.loc[m, "throughput_mbps"] = f["mbps"] * f["ratio"] * (1 - loss_add / 100)
                df.loc[m, "packet_loss_pct"] = np.clip(100 * (1 - f["ratio"]) + loss_add, 0, 100)
        if util > 0.85:
            self._log("UPF", "warning", f"Charge {util:.0%} : {acc_kpps:.0f} kpaquets/s traités sur "
                      f"{self.UPF_KPPS:.0f}", key="upf", every=8)

        # ---------------- détection : IA (atelier 25) + moniteurs à règles
        new_alerts = 0
        sc = self.scorer(df) if self.scorer else None
        if sc is not None and "anomaly_score" in sc:
            for r in sc.itertuples():
                h = self.flags.setdefault(r.ue_id, [])
                h.append(int(r.is_alert))
                del h[:-3]
                if r.is_alert and sum(h) >= 2:
                    conf = getattr(r, "type_confidence", None)
                    model_cat = categorize(r.predicted_type, r.anomaly_score, r.threshold, r.cell_load, conf)
                    cat = categorize(r.predicted_type, r.anomaly_score, r.threshold, r.cell_load, conf,
                                     {"cpu_pct": r.cpu_pct, "packet_loss_pct": r.packet_loss_pct,
                                      "latency_ratio": getattr(r, "latency_ratio", None)})
                    if cat == "normal":
                        continue
                    new_alerts += 1
                    if not any(d["ue_id"] == r.ue_id and d["category"] == cat and self.t - d["t"] < 10
                               for d in self.detections):
                        self.detections.append({"t": self.t, "phase": self.phase, "detector": "IA",
                                                "basis": "modèle" if model_cat == cat else "modèle + règle",
                                                "ue_id": r.ue_id, "category": cat,
                                                "predicted_type": str(r.predicted_type),
                                                "score": round(float(r.anomaly_score), 4),
                                                "threshold": round(float(r.threshold), 4),
                                                "confidence": None if conf is None else round(float(conf), 2)})
                        self._log("IA", "alert", f"{r.ue_id} : {CATEGORIES[cat]} (score {r.anomaly_score:.3f} "
                                  f"> seuil {r.threshold:.3f})", key=f"ia-{r.ue_id}-{cat}", every=10)
        spoof_seen = any(f["kind"] == "spoofed" and f["ratio"] > 0 for f in flows)
        if spoof_seen and not any(d["detector"] == "moniteur anti-usurpation" and self.t - d["t"] < 10
                                  for d in self.detections):
            self.detections.append({"t": self.t, "phase": self.phase, "detector": "moniteur anti-usurpation",
                                    "ue_id": self.attackers[0], "category": "unclassified",
                                    "predicted_type": "ip_spoofing", "score": None, "threshold": None,
                                    "confidence": None})
            new_alerts += 1
        if rogue_attempts and rogue_ok > 0.5 and not any(
                d["detector"] == "moniteur d'authentification" and self.t - d["t"] < 10 for d in self.detections):
            self.detections.append({"t": self.t, "phase": self.phase, "detector": "moniteur d'authentification",
                                    "ue_id": f"imsi-{mask_imsi(ROGUE_IMSI)}", "category": "unclassified",
                                    "predicted_type": "auth_failure_burst", "score": round(rogue_ok * 60, 1),
                                    "threshold": 10.0, "confidence": None})
            self._log("IA", "alert", f"{rogue_ok * 60:.0f} rejets d'authentification/min (seuil 10)",
                      key="authmon", every=10)
            new_alerts += 1
        if self.first_detection_t is None and self.phase == "attack" and new_alerts:
            self.first_detection_t = self.t

        legit = df[legit_mask]
        point = {"t": self.t, "phase": self.phase,
                 "latency_ms": round(float(legit["latency_ms"].mean()), 2),
                 "throughput_mbps": round(float(legit["throughput_mbps"].sum()), 2),
                 "loss_pct": round(float(legit["packet_loss_pct"].mean()), 3),
                 "cpu_pct": round(cpu, 1), "upf_util": round(util, 3),
                 "suspicious_offered": round(suspicious_offered, 2), "suspicious": round(susp_accepted, 2),
                 "alerts": new_alerts}
        self.series.append(point)
        self.t += 1
        return point

    # ------------------------------------------------------------ phases
    def run_until_detection(self) -> dict:
        self.phase = "baseline"
        for _ in range(self.baseline_s):
            self.step()
        self.phase = "attack"
        self._log("LAB", "info", f"Début du scénario « {SCENARIOS[self.scenario]['title']} »", key="start", every=999)
        for _ in range(self.attack_s):
            self.step()
        return {"detected": self.first_detection_t is not None, "detection_t": self.first_detection_t}

    def propose(self) -> list[dict]:
        """Protections proposées à partir des preuves (jamais appliquées sans confirmation)."""
        out = []
        if self.scenario == "dos":
            att = [s for s in self.series if s["phase"] == "attack"]
            for i, a in enumerate(self.attackers):
                out.append({"kind": "firewall", "title": f"Limiter le flot UDP de {a}",
                            "rule": {"id": f"FW-M{i + 1}", "enabled": True, "action": "limit", "proto": "udp",
                                     "src": f"{self.ip[a]}/32", "dst": "any", "dport": None, "limit_pps": 2000,
                                     "comment": f"Mitigation DoS : {a}", "origin": "mitigation"},
                            "evidence": f"{np.mean([s['suspicious_offered'] for s in att]):.0f} Mbit/s UDP "
                                        "en petits paquets depuis 3 UE de test"})
        elif self.scenario == "spoofing":
            out.append({"kind": "anti_spoofing", "title": "Activer le contrôle anti-usurpation sur l'UPF",
                        "evidence": "adresses source différentes de l'adresse de la session PDU"})
        elif self.scenario == "intrusion":
            out.append({"kind": "acl_block", "title": f"Bloquer l'IMSI {mask_imsi(ROGUE_IMSI)} (ACL abonnés)",
                        "imsi": ROGUE_IMSI, "evidence": "rejets d'authentification répétés pour un IMSI inconnu"})
            out.append({"kind": "reg_limit", "title": "Limiter les demandes d'enregistrement à 10/min par IMSI",
                        "value": 10, "evidence": "charge de l'AMF, de l'AUSF et de l'UDM"})
        return out

    def apply(self, proposals: list[dict]) -> dict:
        self.ruleset = apply_proposals(self.ruleset, proposals)
        return self.ruleset

    def run_after(self) -> dict:
        self.phase = "mitigated"
        self._log("LAB", "info", "Protection appliquée par l'opérateur", key="mitig", every=999)
        for _ in range(self.after_s):
            self.step()
        return self.comparison()

    def comparison(self, window: int = 25) -> dict:
        def agg(phase):
            pts = [s for s in self.series if s["phase"] == phase][-window:]
            if not pts:
                return None
            n = len(pts)
            return {"latency_ms": round(sum(p["latency_ms"] for p in pts) / n, 2),
                    "throughput_mbps": round(sum(p["throughput_mbps"] for p in pts) / n, 2),
                    "loss_pct": round(sum(p["loss_pct"] for p in pts) / n, 3),
                    "cpu_pct": round(sum(p["cpu_pct"] for p in pts) / n, 1),
                    "alerts": int(sum(p["alerts"] for p in pts)),
                    "suspicious": round(sum(p["suspicious"] for p in pts) / n, 2),
                    "window_s": n}
        return {"baseline": agg("baseline"), "before": agg("attack"), "after": agg("mitigated"),
                "units": {"latency_ms": "ms", "throughput_mbps": "Mbit/s", "loss_pct": "%", "cpu_pct": "%",
                          "alerts": "alertes", "suspicious": "req/s" if self.scenario == "intrusion" else "Mbit/s"},
                "origin": "simulation (laboratoire isolé du jumeau numérique)"}


def apply_proposals(ruleset: dict, proposals: list[dict]) -> dict:
    rs = copy.deepcopy(ruleset)
    for p in proposals:
        if p["kind"] == "firewall":
            rule = dict(p["rule"])
            rs["firewall"] = [r for r in rs["firewall"] if r["id"] != rule["id"]]
            # les règles de mitigation passent AVANT la règle générique N6 (première correspondance)
            idx = next((i for i, r in enumerate(rs["firewall"]) if r["id"] == "FW-4"), len(rs["firewall"]))
            rs["firewall"].insert(idx, rule)
        elif p["kind"] == "anti_spoofing":
            rs["anti_spoofing"] = True
        elif p["kind"] == "acl_block":
            subs = [s for s in rs["acl"]["subscribers"] if s["imsi"] != p["imsi"]]
            subs.append({"imsi": p["imsi"], "status": "blocked"})
            rs["acl"]["subscribers"] = subs
        elif p["kind"] == "reg_limit":
            rs["acl"]["registration_limit_per_min"] = int(p["value"])
    return rs
