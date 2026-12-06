"""5G Architecture Explorer — architecture SA du laboratoire, état réel et procédures animées.

Règle de fidélité : une adresse, un port ou un état n'est affiché que s'il vient
  * de la topologie du laboratoire (data/topology_lab_real.json),
  * de l'inventaire envoyé par le collecteur (systemd + fichiers YAML Open5GS / UERANSIM),
  * ou d'une mesure (collecteur, Docker, Fabric).
Sinon : « non vérifié ». Les ports des protocoles (NGAP 38412, GTP-U 2152, PFCP 8805) sont les ports
standard 3GPP/IANA et sont présentés comme tels, pas comme la configuration du laboratoire.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

# ----------------------------------------------------------------- catalogue
# kind : où le composant vit. tags : filtres de la page.
CATALOG = {
    "ue": {"name": "User Equipment", "short": "UE", "layer": "users", "tags": ["ran", "slicing"],
           "role": "Terminal 5G : téléphone, capteur ou véhicule.",
           "tech": "Pile NR (RRC, PDCP, RLC, MAC), NAS-5GS, identité SUPI chiffrée en SUCI.",
           "interfaces": ["Uu (radio)", "N1 (NAS vers l'AMF)"], "protocols": ["NR-RRC", "NAS-5GS"]},
    "gnb": {"name": "gNodeB", "short": "gNB", "layer": "ran", "tags": ["ran"],
            "role": "Antenne 5G : relie les terminaux au cœur du réseau.",
            "tech": "Termine la radio NR ; signalisation vers l'AMF (N2), données vers l'UPF (N3).",
            "interfaces": ["Uu", "N2 → AMF", "N3 → UPF", "Xn → gNB voisin"], "protocols": ["NGAP / SCTP", "GTP-U / UDP"]},
    "amf": {"name": "Access and Mobility Management Function", "short": "AMF", "layer": "cp", "tags": ["cp", "core", "slicing"],
            "role": "Accueille les terminaux : enregistrement, sécurité et mobilité.",
            "tech": "Termine N1 (NAS) et N2 (NGAP) ; SEAF de la 5G-AKA ; sélectionne le SMF.",
            "interfaces": ["N1", "N2", "N8", "N11", "N12", "N22", "SBI"], "protocols": ["NAS-5GS", "NGAP", "HTTP/2 SBI"]},
    "smf": {"name": "Session Management Function", "short": "SMF", "layer": "cp", "tags": ["cp", "core", "slicing"],
            "role": "Ouvre les sessions de données et donne une adresse IP au terminal.",
            "tech": "Gestion des sessions PDU, allocation IP, pilotage de l'UPF par PFCP (N4).",
            "interfaces": ["N4 → UPF", "N7 → PCF", "N10 → UDM", "N11 ← AMF", "SBI"], "protocols": ["PFCP", "HTTP/2 SBI"]},
    "ausf": {"name": "Authentication Server Function", "short": "AUSF", "layer": "cp", "tags": ["cp", "core", "security"],
             "role": "Vérifie que le terminal est bien un abonné.",
             "tech": "Serveur d'authentification 5G-AKA / EAP-AKA' ; dérive la clé K_SEAF.",
             "interfaces": ["N12 ← AMF", "N13 → UDM", "SBI"], "protocols": ["HTTP/2 SBI"]},
    "udm": {"name": "Unified Data Management", "short": "UDM", "layer": "cp", "tags": ["cp", "core", "security"],
            "role": "Gère les profils des abonnés.",
            "tech": "Déchiffre le SUCI (SIDF), génère les vecteurs d'authentification, profils de souscription.",
            "interfaces": ["N8 ← AMF", "N10 ← SMF", "N13 ← AUSF", "SBI"], "protocols": ["HTTP/2 SBI"]},
    "udr": {"name": "Unified Data Repository", "short": "UDR", "layer": "cp", "tags": ["cp", "core"],
            "role": "Base de données des abonnés et des politiques.",
            "tech": "Stockage des données de souscription ; MongoDB dans Open5GS.",
            "interfaces": ["N35 ← UDM", "N36 ← PCF", "SBI"], "protocols": ["HTTP/2 SBI"]},
    "nrf": {"name": "NF Repository Function", "short": "NRF", "layer": "cp", "tags": ["cp", "core"],
            "role": "Annuaire : chaque fonction s'y inscrit et y trouve les autres.",
            "tech": "Enregistrement et découverte des NF (Nnrf_NFManagement, Nnrf_NFDiscovery).",
            "interfaces": ["SBI"], "protocols": ["HTTP/2 SBI"]},
    "pcf": {"name": "Policy Control Function", "short": "PCF", "layer": "cp", "tags": ["cp", "core", "slicing"],
            "role": "Fixe les règles : qualité de service, priorités, facturation.",
            "tech": "Règles PCC (5QI, débits garantis) transmises au SMF par N7.",
            "interfaces": ["N7 ← SMF", "N15 ← AMF", "SBI"], "protocols": ["HTTP/2 SBI"]},
    "nssf": {"name": "Network Slice Selection Function", "short": "NSSF", "layer": "cp", "tags": ["cp", "core", "slicing"],
             "role": "Choisit la tranche de réseau (slice) adaptée au terminal.",
             "tech": "Détermine les S-NSSAI autorisés (SST, SD) pour la demande de l'UE.",
             "interfaces": ["N22 ← AMF", "SBI"], "protocols": ["HTTP/2 SBI"]},
    "upf": {"name": "User Plane Function", "short": "UPF", "layer": "up", "tags": ["up", "core", "edge", "security"],
            "role": "Transporte les données des utilisateurs vers Internet.",
            "tech": "Ancre GTP-U (N3), applique les règles PDR/FAR/QER reçues en PFCP (N4), sortie N6.",
            "interfaces": ["N3 ← gNB", "N4 ← SMF", "N6 → DN", "N9 (UPF ↔ UPF)"], "protocols": ["GTP-U", "PFCP", "IP"]},
    "fw": {"name": "Pare-feu N6 / ACL", "short": "FW", "layer": "up", "tags": ["up", "security"],
           "role": "Filtre le trafic entre le cœur et Internet.",
           "tech": "Règles ordonnées allow/deny/limit, anti-usurpation (source = adresse de session), ACL par slice.",
           "interfaces": ["N6"], "protocols": ["IP (nftables sur la VM Open5GS)"]},
    "dn": {"name": "Data Network", "short": "DN", "layer": "dn", "tags": ["up"],
           "role": "Internet et les serveurs d'applications.",
           "tech": "Réseau de données identifié par un DNN (ex. « internet ») ; joint par N6.",
           "interfaces": ["N6"], "protocols": ["IP"]},
    "app": {"name": "Serveur d'application", "short": "App", "layer": "dn", "tags": ["up"],
            "role": "Service consommé par les terminaux (vidéo, IoT, iperf3…).",
            "tech": "Point de terminaison des flux utilisateurs ; iperf3 -s dans le laboratoire.",
            "interfaces": ["N6"], "protocols": ["TCP / UDP"]},
    "mec": {"name": "MEC / Edge", "short": "MEC", "layer": "dn", "tags": ["edge"],
            "role": "Calcul installé près des antennes pour réduire la latence.",
            "tech": "Application Edge derrière un UPF local (ETSI MEC) ; trafic détourné localement.",
            "interfaces": ["N6 local"], "protocols": ["IP"]},
    "mongodb": {"name": "MongoDB", "short": "DB", "layer": "cp", "tags": ["core"],
                "role": "Stocke les abonnés d'Open5GS.",
                "tech": "Base de l'UDR / PCF (collection subscribers).", "interfaces": [], "protocols": ["MongoDB wire"]},
    "docker": {"name": "Docker", "short": "Docker", "layer": "extra", "tags": ["edge"],
               "role": "Conteneurs : 5G Nexus, Fabric, service Edge.", "tech": "Moteur de conteneurs.",
               "interfaces": [], "protocols": []},
    "k8s": {"name": "Kubernetes", "short": "K8s", "layer": "extra", "tags": ["edge"],
            "role": "Orchestration de conteneurs.", "tech": "Non déployé dans ce laboratoire.",
            "interfaces": [], "protocols": []},
    "fabric": {"name": "Hyperledger Fabric", "short": "Fabric", "layer": "extra", "tags": ["blockchain", "security"],
               "role": "Registre infalsifiable des événements réseau.",
               "tech": "Org1 + Org2, canal nexuschannel, chaincode nexusevents.", "interfaces": [], "protocols": ["gRPC/TLS"]},
    "ai": {"name": "IA 5G Nexus", "short": "IA", "layer": "extra", "tags": ["security"],
           "role": "Prédit les handovers, détecte les anomalies, optimise les slices.",
           "tech": "Modèles scikit-learn entraînés sur Kaggle (ateliers 24 à 26).", "interfaces": [], "protocols": ["REST"]},
    "monitoring": {"name": "Collecteur et supervision", "short": "Mon.", "layer": "extra", "tags": ["security"],
                   "role": "Mesure le réseau réel et lit les journaux.",
                   "tech": "ping, iperf3, systemd, logs Open5GS / UERANSIM → API 5G Nexus.", "interfaces": [], "protocols": ["HTTP"]},
    "security": {"name": "Security Center", "short": "Sécu", "layer": "extra", "tags": ["security", "blockchain"],
                 "role": "Règles, laboratoire d'attaques contrôlées, alertes.",
                 "tech": "Firewall, ACL, détection IA + moniteurs, mitigation réversible.", "interfaces": [], "protocols": []},
}

# Positions : 3D (x, y, z) — plan de contrôle surélevé — et 2D (x, y) dans un cadre 1000 × 620.
POS = {
    "amf": ((0.0, 2.6, 1.2), (395, 205)), "smf": ((2.2, 2.6, 1.2), (535, 205)),
    "pcf": ((4.4, 2.6, 1.2), (675, 205)), "nssf": ((6.6, 2.6, 1.2), (815, 205)),
    "ausf": ((0.0, 2.6, -1.2), (395, 95)), "udm": ((2.2, 2.6, -1.2), (535, 95)),
    "udr": ((4.4, 2.6, -1.2), (675, 95)), "nrf": ((6.6, 2.6, -1.2), (815, 95)),
    "mongodb": ((4.4, 2.6, -2.9), (925, 95)),
    "upf": ((2.2, 0.0, 0.0), (535, 375)), "fw": ((4.6, 0.0, 0.0), (680, 375)),
    "dn": ((7.2, 0.0, 0.0), (840, 375)), "app": ((7.2, 0.0, -1.8), (840, 470)), "mec": ((-0.8, 0.0, 2.6), (390, 470)),
    "docker": ((-5.0, 0.0, -5.0), (170, 570)), "k8s": ((-2.6, 0.0, -5.0), (300, 570)),
    "fabric": ((-0.2, 0.0, -5.0), (430, 570)), "ai": ((2.2, 0.0, -5.0), (560, 570)),
    "monitoring": ((4.6, 0.0, -5.0), (690, 570)), "security": ((7.0, 0.0, -5.0), (820, 570)),
}

FLOWS = {
    "registration": {"title": "Enregistrement", "plane": "cp", "steps": [
        ("ue", "gnb", "RRC Setup + Registration Request", "NR-RRC / NAS"),
        ("gnb", "amf", "Initial UE Message", "NGAP · N2"),
        ("amf", "ausf", "Authentification demandée", "Nausf · SBI"),
        ("ausf", "udm", "Vecteur d'authentification", "Nudm · SBI"),
        ("amf", "udm", "Profil de l'abonné", "Nudm_SDM · SBI"),
        ("amf", "gnb", "Initial Context Setup", "NGAP · N2"),
        ("gnb", "ue", "Registration Accept", "NAS · N1")]},
    "authentication": {"title": "Authentification 5G-AKA", "plane": "cp", "steps": [
        ("ue", "amf", "Identité chiffrée (SUCI)", "NAS · N1"),
        ("amf", "ausf", "Demande d'authentification", "Nausf · SBI"),
        ("ausf", "udm", "SUCI → SUPI, vecteur AV", "Nudm · SBI"),
        ("udm", "udr", "Clé et compteur SQN", "Nudr · SBI"),
        ("amf", "ue", "Authentication Request (RAND, AUTN)", "NAS · N1"),
        ("ue", "amf", "Authentication Response (RES*)", "NAS · N1"),
        ("amf", "ue", "Security Mode Command", "NAS · N1")]},
    "session": {"title": "Session PDU", "plane": "cp", "steps": [
        ("ue", "amf", "PDU Session Establishment Request", "NAS · N1"),
        ("amf", "smf", "CreateSMContext (S-NSSAI, DNN)", "Nsmf · SBI"),
        ("smf", "pcf", "Règles de QoS", "Npcf · N7"),
        ("smf", "upf", "PFCP Session Establishment", "PFCP · N4"),
        ("smf", "amf", "N1N2 Message Transfer", "Namf · SBI"),
        ("amf", "gnb", "PDU Session Resource Setup", "NGAP · N2"),
        ("gnb", "ue", "Adresse IP attribuée", "NAS · N1")]},
    "n4": {"title": "SMF ↔ UPF", "plane": "cp", "steps": [
        ("smf", "upf", "PFCP Association", "PFCP · N4"),
        ("smf", "upf", "Règles PDR / FAR / QER", "PFCP · N4"),
        ("upf", "smf", "Rapport d'usage", "PFCP · N4")]},
    "data": {"title": "Données utilisateur", "plane": "up", "steps": [
        ("ue", "gnb", "Paquet IP", "Radio NR"),
        ("gnb", "upf", "Tunnel GTP-U (TEID)", "GTP-U · N3"),
        ("upf", "fw", "Décapsulation", "IP · N6"),
        ("fw", "dn", "Vers Internet", "IP · N6"),
        ("dn", "fw", "Réponse", "IP · N6"),
        ("fw", "upf", "Retour", "IP · N6"),
        ("upf", "gnb", "Tunnel GTP-U", "GTP-U · N3"),
        ("gnb", "ue", "Paquet reçu", "Radio NR")]},
    "handover": {"title": "Handover", "plane": "cp", "steps": [
        ("ue", "gnb", "Measurement Report (A3)", "NR-RRC"),
        ("gnb", "gnb_t", "Handover Request", "XnAP · Xn"),
        ("gnb_t", "gnb", "Handover Request Ack", "XnAP · Xn"),
        ("gnb", "ue", "RRC Reconfiguration", "NR-RRC"),
        ("ue", "gnb_t", "Accès au nouveau gNB", "Radio NR"),
        ("gnb_t", "amf", "Path Switch Request", "NGAP · N2"),
        ("amf", "smf", "Mise à jour de session", "Nsmf · SBI"),
        ("smf", "upf", "Nouveau tunnel N3", "PFCP · N4")]},
    "slicing": {"title": "Sélection de slice", "plane": "cp", "steps": [
        ("ue", "amf", "NSSAI demandé (SST, SD)", "NAS · N1"),
        ("amf", "nssf", "NSSelection", "Nnssf · N22"),
        ("nssf", "amf", "Slices autorisées", "Nnssf · N22"),
        ("amf", "smf", "Session sur la slice choisie", "Nsmf · SBI"),
        ("smf", "upf", "QoS de la slice", "PFCP · N4")]},
    "security": {"title": "Événement de sécurité", "plane": "up", "steps": [
        ("ue", "gnb", "Flot suspect", "Radio NR"),
        ("gnb", "upf", "GTP-U", "N3"),
        ("upf", "fw", "Filtrage", "N6"),
        ("fw", "security", "Alerte + règle proposée", "API"),
        ("security", "fabric", "Empreinte SHA-256 ancrée", "Fabric")]},
}

EDGES = [
    ("ue", "gnb", "Uu", "Radio NR", "radio"),
    ("gnb", "amf", "N2", "NGAP / SCTP (port standard 38412)", "cp"),
    ("gnb", "upf", "N3", "GTP-U / UDP (port standard 2152)", "up"),
    ("smf", "upf", "N4", "PFCP / UDP (port standard 8805)", "cp"),
    ("upf", "fw", "N6", "IP", "up"),
    ("fw", "dn", "N6", "IP", "up"),
    ("fw", "app", "N6", "IP", "up"),
    ("upf", "mec", "N6 local", "IP", "edge"),
    ("udr", "mongodb", "", "stockage", "cp"),
    ("monitoring", "ai", "", "mesures", "extra"),
    ("ai", "security", "", "alertes", "extra"),
    ("security", "fabric", "", "preuves", "extra"),
]
SBI_NFS = ["amf", "smf", "ausf", "udm", "udr", "nrf", "pcf", "nssf"]

STATUS_LABEL = {"verified": "Réel · vérifié", "declared": "Réel · non vérifié", "down": "Indisponible",
                "simulated": "Simulé", "illustrative": "Illustratif", "not_deployed": "Non déployé"}


def _now():
    return datetime.now(timezone.utc)


def _recent(ts: str | None, seconds=120) -> bool:
    if not ts:
        return False
    try:
        return _now() - datetime.fromisoformat(ts.replace("Z", "+00:00")) < timedelta(seconds=seconds)
    except ValueError:
        return False


class ArchitectureService:
    def __init__(self, hub):
        self.hub = hub

    # ------------------------------------------------------------ inventaire
    def ingest_inventory(self, inv: dict) -> dict:
        host = inv.get("host") or inv.get("role") or "inconnu"
        self.hub.db.execute("INSERT OR REPLACE INTO inventory VALUES (?,?,?,?)",
                            (host, inv.get("role", ""), _now().isoformat(), json.dumps(inv, default=str)))
        return {"ok": True, "host": host}

    def inventory(self) -> dict:
        out = {}
        for r in self.hub.db.query("SELECT * FROM inventory"):
            d = json.loads(r["data"])
            d["received_at"] = r["received_at"]
            d["fresh"] = _recent(r["received_at"])
            out.setdefault(r["role"], []).append(d)
        return out

    # ------------------------------------------------------------------ vue
    def view(self) -> dict:
        lab = self.hub.real_topology
        core = lab.get("core", {})
        declared = {n.lower() for n in core.get("nfs", [])}
        inv = self.inventory()
        core_inv = next((c for c in inv.get("core", []) if c.get("fresh")), None) or \
            (inv.get("core", [None])[0] if inv.get("core") else None)
        ran_inv = next((c for c in inv.get("ran", []) if c.get("fresh")), None) or \
            (inv.get("ran", [None])[0] if inv.get("ran") else None)
        nodes = []

        def node(nid, cat_id, status, **kw):
            c = CATALOG[cat_id]
            p3, p2 = kw.pop("pos", POS.get(cat_id, ((0, 0, 0), (0, 0))))
            nodes.append({"id": nid, "type": cat_id, "label": kw.pop("label", c["short"]), "name": c["name"],
                          "layer": c["layer"], "tags": c["tags"], "role": c["role"], "tech": c["tech"],
                          "interfaces": c["interfaces"], "protocols": c["protocols"], "status": status,
                          "status_label": STATUS_LABEL[status], "pos3": list(p3), "pos2": list(p2), **kw})

        # ---- cœur 5G (Open5GS, VM1)
        for nf in ["amf", "smf", "ausf", "udm", "udr", "nrf", "pcf", "nssf", "upf"]:
            facts = {"host": core.get("host"), "ip": core.get("ip"), "source": "topologie du laboratoire"}
            if nf == "upf" and core.get("upf_gateway"):
                facts["ue_gateway"] = core["upf_gateway"]
            ports, status = [], ("declared" if nf in declared else "illustrative")
            if core_inv:
                d = (core_inv.get("nfs") or {}).get(nf)
                if d:
                    status = {"active": "verified"}.get(d["state"], "down" if d["state"] in ("inactive", "failed")
                                                        else status)
                    facts.update({"systemd": f"{d['unit']} : {d['state']}", "config": d.get("config"),
                                  "source": f"collecteur ({core_inv.get('host')}, {core_inv.get('received_at', '')[:19]})"})
                    for sec, eps in (d.get("endpoints") or {}).items():
                        for ep in eps:
                            ports.append({"name": sec.upper(), "address": ep.get("address"), "port": ep.get("port")})
            node(nf, nf, status, facts=facts, ports=ports)
        mongo_state = (core_inv or {}).get("mongodb")
        node("mongodb", "mongodb", "verified" if mongo_state == "active" else "illustrative",
             facts={"systemd": f"mongod : {mongo_state}" if mongo_state else "non vérifié"}, ports=[])

        # ---- RAN (UERANSIM, VM2)
        gnbs = lab.get("gnbs", [])
        ran_g = {g.get("gnb_id"): g for g in (ran_inv or {}).get("gnbs", [])}
        for i, g in enumerate(gnbs[:3]):
            gi = ran_g.get(g["id"], {})
            status = "verified" if gi.get("process") else "declared"
            z = (i - (len(gnbs[:3]) - 1) / 2) * 2.2
            ports = [{"name": k, "address": gi[k], "port": None} for k in ("ngapIp", "gtpIp", "linkIp") if gi.get(k)]
            node(g["id"], "gnb", status, label=g["id"].replace("gnb-", "gNB "),
                 pos=((-3.6, 0.0, z), (215, 395 + (i - (len(gnbs[:3]) - 1) / 2) * 90)),
                 facts={"host": g.get("host"), "ip": g.get("ip"), "amf": gi.get("amf_address"),
                        "plmn": f"{gi['mcc']}-{gi['mnc']}" if gi.get("mcc") else None,
                        "source": "collecteur" if gi else "topologie du laboratoire"}, ports=ports)
        if len(gnbs) < 2:   # le handover a besoin d'un gNB cible : il est illustratif dans ce laboratoire
            node("gnb_t", "gnb", "illustrative", label="gNB cible", pos=((-3.6, 0.0, -2.6), (215, 480)),
                 facts={"note": "un seul gNB dans le laboratoire : gNB cible présenté pour le handover"}, ports=[])

        # ---- UE : mesurés (réel) ou simulés (jumeau)
        ues = self._ues(ran_inv)
        for i, u in enumerate(ues[:4]):
            z = (i - (min(len(ues), 4) - 1) / 2) * 1.5
            node(u["id"], "ue", u["status"], label=u["id"][-7:], pos=((-7.0, 0.0, z), (78, 345 + i * 50)),
                 facts={k: u.get(k) for k in ("imsi", "ip", "slice", "gnb", "state", "source")}, ports=[])
        n_more = max(0, len(ues) - 4)

        # ---- plan utilisateur / réseau de données
        rs = self.hub.security.active()
        node("fw", "fw", "simulated", facts={
            "règles": f"version {rs['version']} : {len(rs['rules']['firewall'])} règles, anti-usurpation "
                      f"{'activé' if rs['rules'].get('anti_spoofing') else 'désactivé'}",
            "laboratoire réel": "script nftables à appliquer manuellement (non vérifié)"}, ports=[])
        node("dn", "dn", "declared" if core.get("upf_gateway") else "illustrative",
             facts={"passerelle UE": core.get("upf_gateway")}, ports=[])
        node("app", "app", "illustrative", facts={"note": "iperf3 -s du laboratoire si `iperf_server` est configuré"},
             ports=[])
        edge = self.hub.db.one("SELECT COUNT(*) n, AVG(edge_rtt_ms) e, AVG(central_rtt_ms) c FROM edge_measures")
        node("mec", "mec", "verified" if edge and edge["n"] else "not_deployed",
             facts={"mesures": edge["n"] if edge else 0,
                    "RTT moyen Edge / central": f"{edge['e']:.1f} / {edge['c']:.1f} ms"
                    if edge and edge["n"] and edge["e"] and edge["c"] else None}, ports=[])

        # ---- technologies complémentaires
        dock, why = self.hub.infra.docker_available()
        node("docker", "docker", "verified" if dock else "not_deployed",
             facts={"où": "machine du backend", "démon Docker": "répond" if dock else why}, ports=[])
        k8s, k8s_why = self.hub.infra.k8s_available()
        node("k8s", "k8s", "verified" if k8s else "not_deployed",
             facts={"cluster": k8s_why, "note": "périmètre de l'étudiant A"}, ports=[])
        fst = self.hub.fabric.status()
        node("fabric", "fabric", "verified" if fst["available"] else "not_deployed",
             facts={"canal": fst["channel"], "chaincode": fst["chaincode"], "hauteur": fst["channel_height"],
                    "état": "en ligne" if fst["available"] else fst["reason"]}, ports=[])
        loaded = [k for k, v in self.hub.models.info()["models"].items() if v.get("loaded")]
        node("ai", "ai", "verified" if loaded else "declared",
             facts={"modèles chargés": ", ".join(loaded) or "chargement en cours"}, ports=[])
        rx = self.hub.last_real_rx
        node("monitoring", "monitoring", "verified" if rx and _now() - rx < timedelta(seconds=60) else "declared",
             facts={"dernière mesure réelle": rx.isoformat()[:19] if rx else "aucune"}, ports=[])
        node("security", "security", "verified", facts={"version des règles": rs["version"]}, ports=[])

        ids = {n["id"] for n in nodes}
        edges = []
        for a, b, iface, proto, plane in EDGES:
            srcs = [n["id"] for n in nodes if n["type"] == a] if a in ("ue", "gnb") else [a]
            dsts = [n["id"] for n in nodes if n["type"] == b] if b in ("gnb",) else [b]
            for s in srcs:
                for d in dsts:
                    # le gNB cible illustratif n'apparaît que dans la procédure de handover
                    if s in ids and d in ids and "gnb_t" not in (s, d):
                        edges.append({"id": f"{s}-{d}", "from": s, "to": d, "iface": iface, "proto": proto,
                                      "plane": plane})
        return {"nodes": nodes, "edges": edges, "sbi": SBI_NFS, "flows": self.flows(),
                "status_labels": STATUS_LABEL, "more_ues": n_more, "mode": self.hub.source,
                "lab": {"core": core.get("ip"), "ran": [g.get("ip") for g in gnbs], "name": lab.get("name")},
                "inventory": {k: [{"host": d.get("host"), "received_at": d.get("received_at"), "fresh": d.get("fresh")}
                                  for d in v] for k, v in inv.items()},
                "generated_at": _now().isoformat()}

    def _ues(self, ran_inv) -> list[dict]:
        out = []
        if ran_inv:
            for u in ran_inv.get("ues", []):
                imsi = u.get("imsi") or ""
                out.append({"id": u["ue_id"], "imsi": (imsi[:5] + "•••••" + imsi[-3:]) if len(imsi) > 8 else imsi or None,
                            "ip": u.get("ip"), "slice": u.get("slice_type"), "gnb": u.get("gnb_id"),
                            "state": "connecté" if u.get("ip") else "sans adresse IP",
                            "status": "verified" if u.get("ip") else "down", "source": "collecteur"})
        if not out:
            snap = self.hub.last_snapshot or {}
            for u in (snap.get("ues") or [])[:6]:
                sim = snap.get("mode") != "real"
                out.append({"id": u["id"], "imsi": None, "ip": None, "slice": u.get("slice"),
                            "gnb": f"{u.get('gnb')} (jumeau)" if sim else u.get("gnb"),
                            "state": "simulé", "status": "simulated" if snap.get("mode") != "real" else "declared",
                            "source": "jumeau numérique" if snap.get("mode") != "real" else "mesures réelles"})
        return out

    def flows(self) -> dict:
        return {k: {"title": v["title"], "plane": v["plane"],
                    "steps": [{"from": a, "to": b, "label": lab, "proto": p} for a, b, lab, p in v["steps"]]}
                for k, v in FLOWS.items()}

    def node_logs(self, node_id: str, limit: int = 6) -> list[dict]:
        comp = node_id.upper()
        rows = self.hub.db.query("SELECT ts, origin, component, level, message FROM security_logs "
                                 "WHERE component=? ORDER BY id DESC LIMIT ?", (comp, limit))
        if node_id in ("amf", "smf", "ausf", "udr", "gnb", "ue") or node_id.startswith("gnb"):
            key = "gnb" if node_id.startswith("gnb") else node_id
            for e in self.hub.db.query("SELECT e.ts, o.payload FROM ledger_events e JOIN offchain_events o "
                                       "ON o.event_id=e.event_id WHERE e.event_type LIKE 'real_%' "
                                       "ORDER BY e.ts DESC LIMIT 60"):
                d = json.loads(e["payload"]).get("data", {})
                if key in str(d.get("log", "")).lower():
                    rows.append({"ts": e["ts"], "origin": "real", "component": comp, "level": "info",
                                 "message": d.get("line", d.get("type"))})
                if len(rows) >= limit:
                    break
        return rows[:limit]

    def ue_path(self, ue_id: str) -> dict:
        v = self.view()
        ue = next((n for n in v["nodes"] if n["id"] == ue_id), None)
        snap_ue = next((u for u in (self.hub.last_snapshot or {}).get("ues", []) if u["id"] == ue_id), None)
        gnb = (snap_ue or {}).get("gnb") or (ue or {}).get("facts", {}).get("gnb")
        gnb_node = gnb if any(n["id"] == gnb for n in v["nodes"]) else next(
            (n["id"] for n in v["nodes"] if n["type"] == "gnb" and n["id"] != "gnb_t"), None)
        return {"ue": ue_id, "known_in_view": bool(ue), "path": [ue_id if ue else "ue", gnb_node, "upf", "fw", "dn"],
                "gnb": gnb_node, "slice": (snap_ue or {}).get("slice"),
                "note": None if ue else "terminal hors des 4 UE représentés : chemin générique affiché"}