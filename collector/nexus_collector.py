#!/usr/bin/env python3
"""Collecteur de métriques RÉELLES Open5GS / UERANSIM -> backend 5G Nexus.

Python 3.8+ et bibliothèque standard uniquement (psutil optionnel) : à copier sur les VM
de l'équipe (étudiants A et B) sans rien installer.

Modes :
  ue     (VM UERANSIM) : pour chaque interface uesimtunX -> ping (latence, gigue, pertes)
                          + iperf3 optionnel (débit) ; suit les logs UE/gNB (handover, enregistrement)
  core   (VM Open5GS)  : CPU / mémoire de la VM et des processus open5gs-* ; suit amf.log / smf.log
  all                  : les deux (si tout est sur la même VM)
  replay               : renvoie un CSV déjà enregistré (tester la chaîne sans le réseau)

Inventaire (toutes les 30 s, page « Architecture 5G ») :
  core : état systemd de chaque NF Open5GS + adresses/ports lus dans /etc/open5gs/<nf>.yaml
  ue   : adresses du gNB lues dans la configuration UERANSIM + IP de chaque uesimtunX
Edge (atelier 12) : si `edge_target` et `central_target` sont renseignés, RTT vers les deux
  (même UE, même instant) -> colonnes edge_rtt_ms / central_rtt_ms.

Exemples :
  python3 nexus_collector.py --config collector_config.json --mode ue
  python3 nexus_collector.py --config collector_config.json --mode core
  python3 nexus_collector.py --config collector_config.json --mode ue --dry-run
  python3 nexus_collector.py --replay mesures.csv --backend http://192.168.56.10:8000
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import datetime, timezone

try:
    import psutil  # type: ignore
except Exception:  # pragma: no cover
    psutil = None

PING_RTT = re.compile(r"=\s*([\d.]+)/([\d.]+)/([\d.]+)/([\d.]+)\s*ms")
PING_LOSS = re.compile(r"([\d.]+)%\s*packet loss")
IMSI = re.compile(r"imsi-(\d{5,15})", re.I)
EVENT_PATTERNS = [
    # Atelier 27 : rejets d'authentification / abonné inconnu (AMF, AUSF, UDM, UDR d'Open5GS)
    ("security_auth_failure", re.compile(r"Cannot find (IMSI|SUCI|SUPI)|not found in (the )?DB|Registration reject|"
                                         r"Authentication (failure|reject)|Illegal UE|MAC failure", re.I)),
    ("handover", re.compile(r"handover|hand-over|\bHO\b", re.I)),
    ("registration_success", re.compile(r"(Initial )?Registration is successful|Registration accept", re.I)),
    ("pdu_session_established", re.compile(r"PDU Session establishment is successful|PDU session.*(establish|created)", re.I)),
    ("ue_context_release", re.compile(r"UE context release|UE-Context-Release", re.I)),
    ("failure", re.compile(r"\b(fail(ed|ure)?|reject(ed)?|timeout)\b", re.I)),
]
GNB = re.compile(r"gnb[-_ ]?(\d+)", re.I)


def now():
    return datetime.now(timezone.utc).isoformat()


class Backend:
    def __init__(self, url: str, token: str = "", dry_run: bool = False, csv_path: str = ""):
        self.url = url.rstrip("/")
        self.token = token
        self.dry = dry_run
        self.csv_path = csv_path
        self._csv_header = None

    def post(self, path: str, payload: dict):
        if self.dry:
            print(f"[DRY] POST {path}: {json.dumps(payload)[:400]}")
            return
        data = json.dumps(payload).encode()
        req = urllib.request.Request(self.url + path, data=data, method="POST",
                                     headers={"Content-Type": "application/json",
                                              **({"Authorization": f"Bearer {self.token}"} if self.token else {})})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return json.loads(r.read() or b"{}")
        except Exception as e:
            print(f"[WARN] envoi {path} impossible : {e}", file=sys.stderr)

    def save_rows(self, rows):
        if not self.csv_path or not rows:
            return
        new = not os.path.exists(self.csv_path)
        keys = sorted({k for r in rows for k in r})
        with open(self.csv_path, "a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
            if new:
                w.writeheader()
            w.writerows(rows)


# ------------------------------------------------------------------ mesures UE
def iface_ip(iface: str) -> str | None:
    try:
        out = subprocess.run(["ip", "-4", "-o", "addr", "show", iface], capture_output=True, text=True).stdout
        m = re.search(r"inet ([\d.]+)", out)
        return m.group(1) if m else None
    except Exception:
        return None


def ping(iface: str, target: str, count: int = 5) -> dict:
    cmd = ["ping", "-I", iface, "-c", str(count), "-i", "0.2", "-W", "1", target]
    out = subprocess.run(cmd, capture_output=True, text=True).stdout
    res = {"latency_ms": None, "jitter_ms": None, "packet_loss_pct": 100.0}
    m = PING_RTT.search(out)
    if m:
        res["latency_ms"] = float(m.group(2))
        res["jitter_ms"] = float(m.group(4))      # mdev ≈ gigue
    l = PING_LOSS.search(out)
    if l:
        res["packet_loss_pct"] = float(l.group(1))
    return res


def iperf(iface: str, server: str, target_mbps: float, duration: int = 2, port: int = 5201) -> dict:
    ip = iface_ip(iface)
    if not ip or not server:
        return {}
    cmd = ["iperf3", "-c", server, "-p", str(port), "-B", ip, "-u", "-b", f"{target_mbps}M", "-t", str(duration), "-J"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=duration + 10)
        j = json.loads(r.stdout)
        s = j["end"].get("sum", j["end"].get("sum_received", {}))
        return {"throughput_mbps": s.get("bits_per_second", 0) / 1e6, "jitter_ms": s.get("jitter_ms"),
                "packet_loss_pct": s.get("lost_percent"), "demand_mbps": target_mbps}
    except Exception as e:
        print(f"[WARN] iperf3 {iface}: {e}", file=sys.stderr)
        return {}


def discover_ues(cfg) -> list[dict]:
    ues = cfg.get("ues") or []
    if ues:
        return ues
    found = sorted(os.path.basename(p) for p in glob.glob("/sys/class/net/uesimtun*"))
    return [{"ue_id": f"uesimtun-{i}", "interface": f, "slice_type": "eMBB", "sst": 1} for i, f in enumerate(found)]


class UeState:
    """gNB courant de chaque UE (mis à jour par les événements de handover)."""
    def __init__(self, ues):
        self.gnb = {u["ue_id"]: u.get("gnb_id") for u in ues}
        self.ho = {}

    def on_event(self, ev):
        if ev.get("type") == "handover" and ev.get("ue_id"):
            self.ho[ev["ue_id"]] = ev
            if ev.get("target_gnb_id"):
                self.gnb[ev["ue_id"]] = ev["target_gnb_id"]


def measure_ues(cfg, state: UeState) -> list[dict]:
    rows = []
    for u in discover_ues(cfg):
        iface = u["interface"]
        if not os.path.exists(f"/sys/class/net/{iface}"):
            rows.append({"timestamp": now(), "ue_id": u["ue_id"], "slice_type": u.get("slice_type"), "sst": u.get("sst"),
                         "gnb_id": state.gnb.get(u["ue_id"]), "latency_ms": None, "packet_loss_pct": 100.0,
                         "throughput_mbps": 0.0, "note": "interface absente (UE déconnecté ?)"})
            continue
        r = {"timestamp": now(), "ue_id": u["ue_id"], "imsi": u.get("imsi"), "slice_type": u.get("slice_type"),
             "sst": u.get("sst"), "gnb_id": state.gnb.get(u["ue_id"]), "scenario_id": cfg.get("scenario_id", "real")}
        r.update(ping(iface, u.get("dn_target", cfg.get("dn_target", "8.8.8.8")), cfg.get("ping_count", 5)))
        r.update(edge_probe(cfg, iface))
        if cfg.get("iperf_server"):
            ip = iperf(iface, cfg["iperf_server"], u.get("target_mbps", 10), cfg.get("iperf_duration_s", 2),
                       u.get("iperf_port", cfg.get("iperf_port", 5201)))
            r.update({k: v for k, v in ip.items() if v is not None})
        ho = state.ho.pop(u["ue_id"], None)
        r["handover_event"] = 1 if ho else 0
        if ho:
            r["handover_success"] = int(ho.get("success", 1))
            r["target_gnb_id"] = ho.get("target_gnb_id")
        rows.append(r)
    return rows


# ------------------------------------------------------------------ mesures cœur
def core_stats(cfg) -> dict:
    st = {"host": os.uname().nodename, "timestamp": now()}
    if psutil:
        st["cpu_pct"] = psutil.cpu_percent(interval=1.0)
        st["mem_pct"] = psutil.virtual_memory().percent
        procs = {}
        for p in psutil.process_iter(["name", "cpu_percent", "memory_percent"]):
            n = p.info["name"] or ""
            if n.startswith("open5gs") or n in cfg.get("core_processes", []):
                procs[n] = {"cpu_pct": p.info["cpu_percent"], "mem_pct": round(p.info["memory_percent"] or 0, 2)}
        st["processes"] = procs
    else:  # repli /proc
        def cpu_times():
            v = list(map(int, open("/proc/stat").readline().split()[1:]))
            return sum(v), v[3] + v[4]
        t1, i1 = cpu_times()
        time.sleep(1.0)
        t2, i2 = cpu_times()
        st["cpu_pct"] = round(100 * (1 - (i2 - i1) / max(t2 - t1, 1)), 2)
        mi = {l.split(":")[0]: int(l.split()[1]) for l in open("/proc/meminfo")}
        st["mem_pct"] = round(100 * (1 - mi["MemAvailable"] / mi["MemTotal"]), 2)
    return st


# ------------------------------------------------------------------ inventaire (atelier 28)
OPEN5GS_NFS = ["nrf", "scp", "amf", "smf", "upf", "ausf", "udm", "udr", "pcf", "nssf", "bsf"]
ADDR = re.compile(r"^\s*-?\s*(address|addr|dev)\s*:\s*([^\s#]+)")
PORT = re.compile(r"^\s*-?\s*port\s*:\s*(\d+)")


def _yaml_endpoints(path: str, nf: str) -> dict:
    """Lecture minimale (sans PyYAML) du bloc `<nf>:` d'un fichier Open5GS (formats 2.6 et 2.7).
    Retourne {section: [{"address":..., "port":...}]} pour sbi / ngap / gtpu / pfcp / metrics (côté serveur
    uniquement) et le sous-réseau des UE. Les valeurs viennent du fichier : rien n'est supposé."""
    out: dict = {}
    if not os.path.exists(path):
        return out
    block, inside = [], False
    for raw in open(path, errors="ignore"):
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        top = not line[0].isspace()
        if top:
            inside = line.strip() == f"{nf}:"
            continue
        if inside:
            block.append(line)
    if not block:
        return out
    base = min(len(l) - len(l.lstrip()) for l in block)
    section, client, cur = None, False, None
    for line in block:
        ind = len(line) - len(line.lstrip())
        txt = line.strip()
        if ind == base:
            section = txt.rstrip(":") if txt.endswith(":") else None
            client, cur = False, None
            continue
        if section is None:
            continue
        if txt.rstrip(":") == "client":
            client = True
            continue
        if txt.rstrip(":") == "server":
            client = False
            continue
        if client:
            continue
        m = ADDR.match(line)
        if m and section in ("sbi", "ngap", "gtpu", "pfcp", "metrics"):
            cur = {"address": m.group(2)}
            out.setdefault(section, []).append(cur)
            continue
        m = PORT.match(line)
        if m and cur is not None:
            cur["port"] = int(m.group(1))
        if section == "session" and "subnet" in txt:
            out.setdefault("ue_subnet", []).append({"address": txt.split(":", 1)[1].strip()})
    return out


def core_inventory(cfg) -> dict:
    conf_dir = cfg.get("open5gs_config_dir", "/etc/open5gs")
    nfs = {}
    for nf in OPEN5GS_NFS:
        unit = f"open5gs-{nf}d"
        try:
            r = subprocess.run(["systemctl", "is-active", unit], capture_output=True, text=True, timeout=5)
            state = r.stdout.strip() or "unknown"
        except (OSError, subprocess.TimeoutExpired):
            state = "unknown"
        path = os.path.join(conf_dir, f"{nf}.yaml")
        nfs[nf] = {"unit": unit, "state": state, "config": path if os.path.exists(path) else None,
                   "endpoints": _yaml_endpoints(path, nf)}
    try:
        mongo = subprocess.run(["systemctl", "is-active", "mongod"], capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        mongo = "unknown"
    return {"host": os.uname().nodename, "role": "core", "ip": cfg.get("core_ip"), "nfs": nfs,
            "mongodb": mongo, "collected_at": now()}


def ran_inventory(cfg) -> dict:
    gnbs = []
    for gc in cfg.get("gnb_configs", []):
        path = os.path.expanduser(gc.get("path", ""))
        d = {"gnb_id": gc.get("gnb_id"), "config": path if os.path.exists(path) else None}
        if os.path.exists(path):
            for line in open(path, errors="ignore"):
                m = re.match(r"\s*(linkIp|ngapIp|gtpIp|mcc|mnc|tac|nci)\s*:\s*'?([^'#\s]+)", line)
                if m:
                    d[m.group(1)] = m.group(2)
                m = re.match(r"\s*-\s*address\s*:\s*([^\s#]+)", line)
                if m:
                    d.setdefault("amf_address", m.group(1))
        try:
            d["process"] = bool(subprocess.run(["pgrep", "-f", "nr-gnb"], capture_output=True).stdout.strip())
        except OSError:
            d["process"] = None
        gnbs.append(d)
    ues = [{"ue_id": u["ue_id"], "imsi": u.get("imsi"), "interface": u["interface"], "ip": iface_ip(u["interface"]),
            "slice_type": u.get("slice_type"), "sst": u.get("sst"), "gnb_id": u.get("gnb_id")}
           for u in discover_ues(cfg)]
    return {"host": os.uname().nodename, "role": "ran", "ip": cfg.get("ran_ip"), "gnbs": gnbs, "ues": ues,
            "edge": {"target": cfg.get("edge_target"), "central": cfg.get("central_target")}, "collected_at": now()}


def edge_probe(cfg, iface: str) -> dict:
    """Atelier 12 : RTT vers le service Edge et vers le service central, depuis la même interface UE."""
    out = {}
    for key, tgt in (("edge_rtt_ms", cfg.get("edge_target")), ("central_rtt_ms", cfg.get("central_target"))):
        if tgt:
            out[key] = ping(iface, tgt, cfg.get("ping_count", 5)).get("latency_ms")
    return out


# ------------------------------------------------------------------ suivi des logs
def follow(path: str, on_line, stop: threading.Event):
    while not stop.is_set() and not os.path.exists(path):
        time.sleep(2)
    with open(path, errors="ignore") as f:
        f.seek(0, os.SEEK_END)
        while not stop.is_set():
            line = f.readline()
            if not line:
                time.sleep(0.3)
                continue
            on_line(path, line)


def parse_line(path, line, imsi2ue) -> dict | None:
    for typ, rx in EVENT_PATTERNS:
        if rx.search(line):
            ev = {"type": typ, "timestamp": now(), "log": os.path.basename(path), "line": line.strip()[:300]}
            m = IMSI.search(line)
            if m:
                ev["imsi"] = m.group(1)
                ev["ue_id"] = imsi2ue.get(m.group(1), f"imsi-{m.group(1)}")
            if typ == "handover":
                g = GNB.findall(line)
                if g:
                    ev["target_gnb_id"] = f"gnb-{g[-1]}"
                ev["success"] = 0 if re.search(r"fail|reject", line, re.I) else 1
            return ev
    return None


def start_log_followers(cfg, backend: Backend, state: UeState, stop):
    imsi2ue = {str(u.get("imsi", "")): u["ue_id"] for u in cfg.get("ues", []) if u.get("imsi")}
    files = []
    for k in ("ue", "gnb", "amf", "smf", "ausf", "udr"):
        v = cfg.get("logs", {}).get(k)
        files += v if isinstance(v, list) else ([v] if v else [])
    buf, lock = [], threading.Lock()

    def on_line(path, line):
        ev = parse_line(path, line, imsi2ue)
        if ev:
            state.on_event(ev)
            with lock:
                buf.append(ev)

    for f in files:
        threading.Thread(target=follow, args=(f, on_line, stop), daemon=True).start()

    def flusher():
        while not stop.is_set():
            time.sleep(2)
            with lock:
                evs, buf[:] = buf[:], []
            if evs:
                backend.post("/api/ingest/events", {"events": evs})
    threading.Thread(target=flusher, daemon=True).start()
    return files


# ------------------------------------------------------------------ replay
def replay(path, backend: Backend, speed: float = 1.0, batch_s: int = 1):
    with open(path) as f:
        rows = list(csv.DictReader(f))
    rows.sort(key=lambda r: r.get("timestamp", ""))
    by_ts = {}
    for r in rows:
        by_ts.setdefault(r.get("timestamp", ""), []).append(
            {k: (float(v) if re.fullmatch(r"-?\d+(\.\d+)?", v or "") else (v or None)) for k, v in r.items()})
    for ts, group in by_ts.items():
        for g in group:
            g["timestamp"] = now()
        backend.post("/api/ingest/metrics", {"rows": group})
        time.sleep(batch_s / speed)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="collector_config.json")
    ap.add_argument("--mode", choices=["ue", "core", "all"], default="ue")
    ap.add_argument("--backend")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--save-csv", default="", help="enregistre aussi les lignes localement (pour Kaggle)")
    ap.add_argument("--replay", help="CSV au schéma commun à renvoyer au backend")
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--once", action="store_true", help="une seule mesure puis sortie (test)")
    a = ap.parse_args()

    cfg = json.load(open(a.config)) if os.path.exists(a.config) else {}
    backend = Backend(a.backend or cfg.get("backend_url", "http://127.0.0.1:8000"), cfg.get("token", ""),
                      a.dry_run, a.save_csv or cfg.get("save_csv", ""))
    if a.replay:
        return replay(a.replay, backend, a.speed)

    stop = threading.Event()
    state = UeState(discover_ues(cfg))
    files = start_log_followers(cfg, backend, state, stop)
    print(f"[nexus-collector] mode={a.mode} backend={backend.url} logs suivis={files}")
    interval = float(cfg.get("interval_s", 5))
    last_inv = 0.0
    try:
        while True:
            t0 = time.time()
            if t0 - last_inv > 30:
                last_inv = t0
                if a.mode in ("core", "all"):
                    backend.post("/api/ingest/inventory", core_inventory(cfg))
                if a.mode in ("ue", "all"):
                    backend.post("/api/ingest/inventory", ran_inventory(cfg))
            if a.mode in ("core", "all"):
                backend.post("/api/ingest/core", core_stats(cfg))
            if a.mode in ("ue", "all"):
                rows = measure_ues(cfg, state)
                if rows:
                    backend.post("/api/ingest/metrics", {"rows": rows})
                    backend.save_rows(rows)
                    print(f"{now()} {len(rows)} UE mesurés | " + ", ".join(
                        f"{r['ue_id']}:{r.get('latency_ms')}ms" for r in rows[:4]))
            if a.once:
                break
            time.sleep(max(0.0, interval - (time.time() - t0)))
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()


if __name__ == "__main__":
    main()
