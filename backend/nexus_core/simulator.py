"""Simulateur réseau 5G à pas de temps (1 s).

Il sert à TROIS choses (une seule source de vérité) :
  1. générer les datasets synthétiques `synthetic_demo` (Atelier 14) ;
  2. alimenter le Digital Twin en direct et exécuter des scénarios (Atelier 20) ;
  3. fournir des « fake metrics » live au backend tant que le réseau réel n'est pas branché.

Les relations sont réalistes mais bruitées (shadowing corrélé, fading, bruit
log-normal) afin de ne pas créer de liens artificiellement parfaits.
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from .schema import SLICE_PROFILES, SLICES
from .topology import DEFAULT_TOPOLOGY, pathloss_db

NOISE_DBM = -122.0          # bruit thermique par RE (30 kHz) + NF
A3_HYST_DB = 3.0
A3_TTT_STEPS = 3
SLICE_BASE_DEMAND = {"eMBB": 30.0, "URLLC": 3.0, "mMTC": 0.1}
SLICE_BASE_LAT = {"eMBB": 12.0, "URLLC": 3.0, "mMTC": 35.0}
SLICE_QUEUE_W = {"eMBB": 1.0, "URLLC": 0.3, "mMTC": 1.5}   # URLLC priorisé dans l'ordonnanceur
SLICE_PHASE = {"eMBB": 0.0, "URLLC": 1.3, "mMTC": 2.6}


def default_anomaly_plan(n_steps: int, n_ue: int, rng: np.random.Generator,
                         n_events: int = 6) -> list[dict]:
    types = ["ddos_flood", "latency_spike", "signal_drop", "upf_overload", "packet_loss_burst"]
    plan = []
    for _ in range(n_events):
        t = str(rng.choice(types))
        dur = int(rng.integers(20, 90))
        start = int(rng.integers(60, max(61, n_steps - dur - 1)))
        k = n_ue if t == "upf_overload" else int(rng.integers(1, max(2, n_ue // 5) + 1))
        ues = sorted(rng.choice(n_ue, size=min(k, n_ue), replace=False).tolist())
        plan.append({"type": t, "start": start, "duration": dur, "ues": ues})
    return plan


class NetworkSimulator:
    def __init__(self, topology: dict | None = None, n_ue: int = 30, seed: int = 42,
                 slice_mix=(0.5, 0.2, 0.3), load_factor: float = 1.0, speed_factor: float = 1.0,
                 start_time: datetime | None = None, scenario_id: str = "baseline",
                 source: str = "synthetic_demo", anomaly_plan: list[dict] | None = None,
                 demand_period_s: int = 600, allocation: dict | None = None):
        self.topo = topology or DEFAULT_TOPOLOGY
        self.rng = np.random.default_rng(seed)
        self.n_ue = n_ue
        self.load_factor = load_factor
        self.speed_factor = speed_factor
        self.scenario_id = scenario_id
        self.source = source
        self.period = demand_period_s
        self.anomaly_plan = anomaly_plan or []
        # allocation: part de capacité réservée par slice (None = best effort partagé)
        self.allocation = allocation
        self.t = 0
        self.t0 = start_time or datetime(2026, 11, 1, 8, 0, tzinfo=timezone.utc)

        g = self.topo["gnbs"]
        self.gnb_ids = [x["id"] for x in g]
        self.gnb_pos = np.array([x["position"] for x in g], dtype=float)
        self.gnb_tx = np.array([x["tx_power_dbm"] for x in g], dtype=float)
        self.gnb_cap = np.array([x["capacity_mbps"] for x in g], dtype=float)
        self.f_ghz = self.topo.get("frequency_ghz", 3.5)
        a = self.topo["area"]
        self.area = (a["xmin"], a["xmax"], a["ymin"], a["ymax"])

        r = self.rng
        self.slice = r.choice(SLICES, size=n_ue, p=np.array(slice_mix) / np.sum(slice_mix))
        mob = []
        for s in self.slice:
            if s == "mMTC":
                mob.append("static" if r.random() < 0.85 else "pedestrian")
            elif s == "URLLC":
                mob.append("vehicle" if r.random() < 0.5 else "static")
            else:
                mob.append("vehicle" if r.random() < 0.3 else "pedestrian")
        self.mobility = np.array(mob)
        vmin = np.where(self.mobility == "vehicle", 8.0, np.where(self.mobility == "pedestrian", 0.8, 0.0))
        vmax = np.where(self.mobility == "vehicle", 20.0, np.where(self.mobility == "pedestrian", 1.8, 0.0))
        self.vmin, self.vmax = vmin * speed_factor, vmax * speed_factor
        self.pos = self._rand_points(n_ue)
        self.wp = self._rand_points(n_ue)
        self.speed = r.uniform(self.vmin, self.vmax + 1e-9)
        self.activity = r.lognormal(0.0, 0.35, n_ue)
        self.shadow = r.normal(0, 4.0, (n_ue, len(g)))
        self.ttt = np.zeros(n_ue, dtype=int)
        self.ue_ids = [f"ue-{i + 1:03d}" for i in range(n_ue)]
        self.imsi = [f"999700000000{i + 1:03d}" for i in range(n_ue)]
        rsrp = self._rsrp()
        self.serving = rsrp.argmax(axis=1)
        self.last = None

    # ------------------------------------------------------------------ utils
    def _rand_points(self, n):
        x0, x1, y0, y1 = self.area
        return np.column_stack([self.rng.uniform(x0, x1, n), self.rng.uniform(y0, y1, n)])

    def _rsrp(self):
        d = np.linalg.norm(self.pos[:, None, :] - self.gnb_pos[None, :, :], axis=2)
        pl = 28.0 + 22.0 * np.log10(np.maximum(d, 10.0)) + 20.0 * math.log10(self.f_ghz)
        return self.gnb_tx[None, :] - 30.0 - pl + self.shadow

    def _active(self):
        act = []
        for ev in self.anomaly_plan:
            if ev["start"] <= self.t < ev["start"] + ev["duration"]:
                act.append(ev)
        return act

    # ------------------------------------------------------------------- step
    def step(self, dt: float = 1.0) -> dict:
        r, n = self.rng, self.n_ue
        # 1) mobilité (random waypoint)
        vec = self.wp - self.pos
        dist = np.linalg.norm(vec, axis=1)
        mv = self.speed * dt
        arrived = dist <= mv
        with np.errstate(invalid="ignore", divide="ignore"):
            unit = np.where(dist[:, None] > 0, vec / dist[:, None], 0.0)
        self.pos = np.where(arrived[:, None], self.wp, self.pos + unit * mv[:, None])
        if arrived.any():
            k = int(arrived.sum())
            self.wp[arrived] = self._rand_points(k)
            self.speed[arrived] = r.uniform(self.vmin[arrived], self.vmax[arrived] + 1e-9)

        # 2) canal radio : shadowing corrélé AR(1) + fading rapide
        rho = 0.97
        self.shadow = rho * self.shadow + math.sqrt(1 - rho ** 2) * r.normal(0, 4.0, self.shadow.shape)
        rsrp = self._rsrp() + r.normal(0, 1.0, self.shadow.shape)

        active = self._active()
        labels = np.array(["none"] * n, dtype=object)
        for ev in active:
            if ev["type"] == "signal_drop":
                for u in ev["ues"]:
                    rsrp[u, :] -= 25.0
                    labels[u] = "signal_drop"

        # 3) handover A3 (voisine > serveuse + hystérésis pendant TTT)
        idx = np.arange(n)
        serv_rsrp = rsrp[idx, self.serving]
        masked = rsrp.copy()
        masked[idx, self.serving] = -np.inf
        nb = masked.argmax(axis=1)
        nb_rsrp = masked[idx, nb]
        cond = nb_rsrp > serv_rsrp + A3_HYST_DB
        self.ttt = np.where(cond, self.ttt + 1, 0)
        ho = self.ttt >= A3_TTT_STEPS
        p_succ = np.where(serv_rsrp > -110, 0.97, 0.80) - 0.004 * np.clip(self.speed - 15, 0, None)
        succ = ho & (r.random(n) < p_succ)
        target = np.where(ho, nb, -1)
        self.serving = np.where(succ, nb, self.serving)
        self.ttt[ho] = 0
        serv_rsrp = rsrp[idx, self.serving]
        masked = rsrp.copy()
        masked[idx, self.serving] = -np.inf
        nb = masked.argmax(axis=1)
        nb_rsrp = masked[idx, nb]

        # 4) trafic demandé (cycle de charge + bruit)
        phase = np.array([SLICE_PHASE[s] for s in self.slice])
        base = np.array([SLICE_BASE_DEMAND[s] for s in self.slice])
        cyc = 1.0 + 0.35 * np.sin(2 * math.pi * self.t / self.period + phase)
        demand = base * self.activity * cyc * self.load_factor * r.lognormal(0, 0.25, n)
        for ev in active:
            if ev["type"] == "ddos_flood":
                for u in ev["ues"]:
                    demand[u] *= r.uniform(15, 40)
                    labels[u] = "ddos_flood"

        # 5) charge cellule et SINR
        load = np.zeros(len(self.gnb_ids))
        np.add.at(load, self.serving, demand)
        load = load / self.gnb_cap
        lin = 10 ** (rsrp / 10.0)
        w = lin * np.minimum(load, 1.0)[None, :]
        w[idx, self.serving] = 0.0
        interf = w.sum(axis=1)
        sinr = serv_rsrp - 10 * np.log10(10 ** (NOISE_DBM / 10) + interf)
        se = np.minimum(np.log2(1 + 10 ** (sinr / 10)), 7.4)

        cell_load = load[self.serving]
        share = np.minimum(1.0, 1.0 / np.maximum(cell_load, 1e-6))
        if self.allocation:   # garantie par slice (utilisée par l'optimiseur, Atelier 26)
            for s in SLICES:
                m = self.slice == s
                if not m.any():
                    continue
                for gi in range(len(self.gnb_ids)):
                    mm = m & (self.serving == gi)
                    if mm.any():
                        cap_s = self.allocation.get(s, 1 / 3) * self.gnb_cap[gi]
                        share[mm] = np.minimum(1.0, cap_s / max(demand[mm].sum(), 1e-6))
        radio = np.clip(se / 4.0, 0.15, 1.0)
        thr = demand * share * radio * r.lognormal(0, 0.08, n)

        # 6) latence / gigue / pertes
        # charge effective vue par l'UE : demande / capacité qui lui est réservée
        eff_load = np.where(share < 1.0, 1.0 / np.maximum(share, 1e-3), cell_load)
        rho_eff = np.minimum(eff_load, 0.97)
        qw = np.array([SLICE_QUEUE_W[s] for s in self.slice])
        lat = (np.array([SLICE_BASE_LAT[s] for s in self.slice])
               + 4.0 * qw * rho_eff / (1 - rho_eff)
               + 6.0 * (1 - radio))
        lat = lat * r.lognormal(0, 0.12, n)
        lat = lat + np.where(ho & succ, r.uniform(15, 40, n), 0) + np.where(ho & ~succ, r.uniform(100, 250, n), 0)
        loss = 0.05 + 6.0 * np.clip(eff_load - 0.9, 0, None) + 0.4 * np.clip(-105 - serv_rsrp, 0, None)
        loss = loss + np.where(ho & ~succ, r.uniform(5, 20, n), 0)
        loss = loss * r.lognormal(0, 0.3, n)

        mean_load = float(np.mean(load))
        cpu = 12 + 55 * min(mean_load, 1.2) + r.normal(0, 3)
        mem = 38 + 18 * min(mean_load, 1.2) + r.normal(0, 1.5)

        for ev in active:
            t = ev["type"]
            for u in ev["ues"]:
                if t == "latency_spike":
                    lat[u] += r.uniform(80, 220)
                    labels[u] = t
                elif t == "packet_loss_burst":
                    loss[u] += r.uniform(10, 30)
                    labels[u] = t
                elif t == "ddos_flood":
                    loss[u] += r.uniform(3, 12)
            if t == "ddos_flood":
                cpu += 30
            if t == "upf_overload":
                cpu = r.uniform(93, 99.5)
                mem += 25
                lat += r.uniform(30, 60, n)
                loss += r.uniform(1, 4, n)
                for u in ev["ues"]:
                    labels[u] = "upf_overload"

        jitter = (0.08 + 0.12 * rho_eff) * lat * r.lognormal(0, 0.3, n)
        ts = self.t0 + timedelta(seconds=self.t)
        row = {
            "timestamp": np.repeat(np.datetime64(ts.replace(tzinfo=None), "ms"), n),
            "source": self.source,
            "scenario_id": self.scenario_id,
            "ue_id": self.ue_ids,
            "imsi": self.imsi,
            "gnb_id": [self.gnb_ids[i] for i in self.serving],
            "slice_type": self.slice,
            "sst": [SLICE_PROFILES[s]["sst"] for s in self.slice],
            "x_m": self.pos[:, 0].round(2),
            "y_m": self.pos[:, 1].round(2),
            "speed_mps": self.speed.round(2),
            "rsrp_dbm": serv_rsrp.round(2),
            "sinr_db": sinr.round(2),
            "neighbor_gnb_id": [self.gnb_ids[i] for i in nb],
            "neighbor_rsrp_dbm": nb_rsrp.round(2),
            "latency_ms": np.clip(lat, 0.5, 5000).round(3),
            "jitter_ms": np.clip(jitter, 0, 2000).round(3),
            "throughput_mbps": np.clip(thr, 0, None).round(4),
            "demand_mbps": demand.round(4),
            "packet_loss_pct": np.clip(loss, 0, 100).round(3),
            "cpu_pct": float(np.clip(cpu, 0, 100)),
            "mem_pct": float(np.clip(mem, 0, 100)),
            "cell_load": cell_load.round(4),
            "handover_event": ho.astype(int),
            "handover_success": np.where(ho, succ.astype(int), 0),
            "target_gnb_id": [self.gnb_ids[i] if i >= 0 else "" for i in target],
            "is_anomaly": (labels != "none").astype(int),
            "anomaly_type": labels,
        }
        self.last = {"row": row, "load": load, "t": self.t}
        self.t += 1
        return row

    def run(self, n_steps: int) -> pd.DataFrame:
        frames = [pd.DataFrame(self.step()) for _ in range(n_steps)]
        df = pd.concat(frames, ignore_index=True)
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
        return df

    # ---------------------------------------------------- vue Digital Twin
    def snapshot(self) -> dict:
        if self.last is None:
            self.step()
        row, load = self.last["row"], self.last["load"]
        ues = []
        for i in range(self.n_ue):
            ues.append({
                "id": self.ue_ids[i], "slice": str(self.slice[i]), "mobility": str(self.mobility[i]),
                "x": float(row["x_m"][i]), "y": float(row["y_m"][i]), "speed": float(row["speed_mps"][i]),
                "gnb": row["gnb_id"][i], "rsrp": float(row["rsrp_dbm"][i]), "sinr": float(row["sinr_db"][i]),
                "latency": float(row["latency_ms"][i]), "throughput": float(row["throughput_mbps"][i]),
                "loss": float(row["packet_loss_pct"][i]), "handover": int(row["handover_event"][i]),
                "anomaly": str(row["anomaly_type"][i]),
            })
        gnbs = []
        for gi, g in enumerate(self.topo["gnbs"]):
            m = [u for u in ues if u["gnb"] == g["id"]]
            st = "normal"
            if load[gi] > 0.9:
                st = "congestion"
            if any(u["anomaly"] != "none" for u in m):
                st = "anomaly"
            gnbs.append({"id": g["id"], "label": g["label"], "x": g["position"][0], "y": g["position"][1],
                         "load": float(load[gi]), "n_ue": len(m), "capacity_mbps": g["capacity_mbps"],
                         "state": st,
                         "avg_latency": float(np.mean([u["latency"] for u in m])) if m else 0.0})
        return {"t": int(self.last["t"]), "timestamp": str(row["timestamp"][0]),
                "cpu_pct": float(row["cpu_pct"]), "mem_pct": float(row["mem_pct"]),
                "core": self.topo["core"], "gnbs": gnbs, "ues": ues, "scenario_id": self.scenario_id}
