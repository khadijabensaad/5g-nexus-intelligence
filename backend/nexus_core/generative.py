"""Atelier 23 – IA générative pour datasets et configurations réseau.

Méthode documentée : **copule gaussienne conditionnelle par slice** (modèle génératif
probabiliste) :
  1. pour chaque slice, chaque variable numérique est transformée en score normal via
     sa fonction de répartition empirique (marges apprises) ;
  2. on estime la matrice de corrélation des scores normaux (dépendances) ;
  3. on échantillonne une loi normale multivariée puis on revient dans l'espace
     d'origine par les quantiles empiriques interpolés.
Avantages : rapide, sans GPU, reproductible, conserve marges + corrélations,
fonctionne sur la VM. Le notebook Kaggle propose CTGAN en option pour comparaison.

Validation : test KS par colonne, écart de moyennes/écarts-types, écart des matrices
de corrélation, taux de violation des contraintes, diversité (doublons).
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
from scipy import stats

from .schema import SLICE_PROFILES, SLICES, COLUMNS

DEFAULT_GEN_COLUMNS = ["latency_ms", "jitter_ms", "throughput_mbps", "demand_mbps", "packet_loss_pct",
                       "rsrp_dbm", "sinr_db", "speed_mps", "cpu_pct", "mem_pct"]
BOUNDS = {c.name: (c.min, c.max) for c in COLUMNS if c.min is not None}


class GaussianCopulaGenerator:
    def __init__(self, columns=None, seed=0):
        self.columns = columns or DEFAULT_GEN_COLUMNS
        self.rng = np.random.default_rng(seed)
        self.models = {}
        self.slice_probs = {}

    def fit(self, df: pd.DataFrame):
        d = df[df["is_anomaly"].fillna(0) == 0] if "is_anomaly" in df else df
        cols = [c for c in self.columns if c in d]
        self.columns = cols
        vc = d["slice_type"].value_counts(normalize=True)
        self.slice_probs = vc.to_dict()
        for s in vc.index:
            x = d.loc[d["slice_type"] == s, cols].dropna()
            if len(x) > 20000:
                x = x.sample(20000, random_state=0)
            q = np.linspace(0, 1, 501)
            quant = {c: np.quantile(x[c].values, q) for c in cols}
            u = x.rank(pct=True).clip(1e-4, 1 - 1e-4)
            z = stats.norm.ppf(u.values)
            corr = np.corrcoef(z, rowvar=False)
            corr = np.nan_to_num(corr) + 1e-6 * np.eye(len(cols))
            self.models[s] = {"q": q, "quant": quant, "corr": corr}
        return self

    def sample(self, n: int, slice_mix: dict | None = None) -> pd.DataFrame:
        mix = slice_mix or self.slice_probs
        keys = [s for s in mix if s in self.models]
        p = np.array([mix[s] for s in keys], float)
        p /= p.sum()
        counts = self.rng.multinomial(n, p)
        frames = []
        for s, k in zip(keys, counts):
            if k == 0:
                continue
            m = self.models[s]
            z = self.rng.multivariate_normal(np.zeros(len(self.columns)), m["corr"], size=k)
            u = stats.norm.cdf(z)
            data = {c: np.interp(u[:, i], m["q"], m["quant"][c]) for i, c in enumerate(self.columns)}
            f = pd.DataFrame(data)
            f["slice_type"] = s
            frames.append(f)
        out = pd.concat(frames, ignore_index=True).sample(frac=1.0, random_state=0).reset_index(drop=True)
        out["source"] = "generated_ai"
        return enforce_constraints(out)

    def to_json(self):
        return {s: {"corr": m["corr"].round(4).tolist(),
                    "quantiles": {c: m["quant"][c][::50].round(4).tolist() for c in self.columns}}
                for s, m in self.models.items()}


def enforce_constraints(df: pd.DataFrame) -> pd.DataFrame:
    """Contrôle des valeurs (étape 6 de l'atelier) : bornes du schéma + cohérence physique."""
    d = df.copy()
    n_fix = 0
    for c in d.columns:
        if c in BOUNDS:
            lo, hi = BOUNDS[c]
            bad = (d[c] < lo) | (d[c] > hi)
            n_fix += int(bad.sum())
            d[c] = d[c].clip(lo, hi)
    if "throughput_mbps" in d and "demand_mbps" in d:
        bad = d["throughput_mbps"] > 1.05 * d["demand_mbps"]
        n_fix += int(bad.sum())
        d.loc[bad, "throughput_mbps"] = d.loc[bad, "demand_mbps"] * 1.05
    d.attrs["constraint_corrections"] = n_fix
    return d


def validate(real: pd.DataFrame, synth: pd.DataFrame, columns=None) -> dict:
    cols = [c for c in (columns or DEFAULT_GEN_COLUMNS) if c in real and c in synth]
    r = real[real["is_anomaly"].fillna(0) == 0] if "is_anomaly" in real else real
    per_col = {}
    for c in cols:
        a, b = r[c].dropna(), synth[c].dropna()
        a = a.sample(min(20000, len(a)), random_state=0).values
        b = b.sample(min(20000, len(b)), random_state=0).values
        ks = stats.ks_2samp(a, b)
        per_col[c] = {"ks_stat": round(float(ks.statistic), 4), "real_mean": round(float(a.mean()), 3),
                      "synth_mean": round(float(b.mean()), 3), "real_std": round(float(a.std()), 3),
                      "synth_std": round(float(b.std()), 3)}
    cr = r[cols].corr().values
    cs = synth[cols].corr().values
    viol = 0
    for c in cols:
        lo, hi = BOUNDS.get(c, (None, None))
        if lo is not None:
            viol += int(((synth[c] < lo) | (synth[c] > hi)).sum())
    # cohérence physique : débit servi <= débit demandé * 1.3 (bruit de mesure)
    if "throughput_mbps" in synth and "demand_mbps" in synth:
        viol += int((synth["throughput_mbps"] > 1.3 * synth["demand_mbps"] + 0.05).sum())
    mean_ks = float(np.mean([v["ks_stat"] for v in per_col.values()]))
    corr_err = float(np.abs(cr - cs).mean())
    dup = float(synth.round(3).duplicated().mean())
    score = max(0.0, 1 - mean_ks) * 0.5 + max(0.0, 1 - corr_err) * 0.3 + (1 - viol / max(len(synth), 1)) * 0.2
    return {"columns": per_col, "mean_ks": round(mean_ks, 4), "corr_mean_abs_error": round(corr_err, 4),
            "constraint_violations": viol, "violation_rate": round(viol / max(len(synth), 1), 5),
            "duplicate_rate": round(dup, 5), "representativeness_score": round(score, 4),
            "verdict": "VALIDÉ" if (mean_ks < 0.1 and corr_err < 0.1 and viol / max(len(synth), 1) < 0.01)
            else "À AMÉLIORER",
            "corr_real": np.round(cr, 3).tolist(), "corr_synth": np.round(cs, 3).tolist(), "corr_columns": cols}


# ------------------------------------------------------------- profils UE
def generate_ue_profiles(n: int, seed=0, slice_mix=None) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    mix = slice_mix or {"eMBB": 0.5, "URLLC": 0.2, "mMTC": 0.3}
    sl = rng.choice(list(mix), size=n, p=np.array(list(mix.values())) / sum(mix.values()))
    rows = []
    for i, s in enumerate(sl):
        if s == "mMTC":
            mob, sp = ("static", 0.0) if rng.random() < 0.85 else ("pedestrian", rng.uniform(0.8, 1.8))
            app = rng.choice(["smart_meter", "env_sensor", "asset_tracker"])
        elif s == "URLLC":
            mob, sp = ("vehicle", rng.uniform(8, 20)) if rng.random() < 0.5 else ("static", 0.0)
            app = rng.choice(["v2x", "factory_robot", "remote_surgery_sim"])
        else:
            mob, sp = ("vehicle", rng.uniform(8, 20)) if rng.random() < 0.3 else ("pedestrian", rng.uniform(0.8, 1.8))
            app = rng.choice(["video_4k", "cloud_gaming", "web", "vr"])
        prof = SLICE_PROFILES[s]
        rows.append({"ue_id": f"gen-ue-{i + 1:04d}", "imsi": f"99970{1000000000 + i:010d}", "slice_type": s,
                     "sst": prof["sst"], "sd": prof["sd"], "application": app, "mobility": mob,
                     "speed_mps": round(float(sp), 2),
                     "mean_demand_mbps": round(float({"eMBB": 30, "URLLC": 3, "mMTC": 0.1}[s] * rng.lognormal(0, 0.35)), 4),
                     "session_duration_s": int(rng.integers(60, 3600)), "source": "generated_ai"})
    return pd.DataFrame(rows)


def generate_traffic(ue_profiles: pd.DataFrame, duration_s=300, seed=0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    out = []
    for _, u in ue_profiles.iterrows():
        t = np.arange(duration_s)
        burst = rng.random(duration_s) < (0.02 if u["slice_type"] == "eMBB" else 0.005)
        dem = u["mean_demand_mbps"] * (1 + 0.3 * np.sin(2 * np.pi * t / 300 + rng.uniform(0, 6))) \
            * rng.lognormal(0, 0.2, duration_s) * np.where(burst, 3, 1)
        out.append(pd.DataFrame({"t_s": t, "ue_id": u["ue_id"], "slice_type": u["slice_type"],
                                 "demand_mbps": dem.round(4)}))
    df = pd.concat(out, ignore_index=True)
    df["source"] = "generated_ai"
    return df


# ------------------------------------------------------ configs de slices
def generate_slice_config(capacity_mbps: float = 1200.0, n_variants: int = 1, seed=0) -> list[dict]:
    """Génère des configurations de slices type Open5GS (AMF/SMF/PCF) puis les VALIDE.
    Elles ne sont JAMAIS appliquées automatiquement au réseau."""
    rng = np.random.default_rng(seed)
    configs = []
    for v in range(n_variants):
        share = rng.dirichlet([5, 2, 1])
        slices = []
        for s, sh in zip(SLICES, share):
            prof = SLICE_PROFILES[s]
            gbr = round(float(capacity_mbps * sh * 0.6), 1) if s != "mMTC" else 0.0
            ambr = round(float(capacity_mbps * sh), 1)
            slices.append({"slice_type": s, "sst": prof["sst"], "sd": prof["sd"], "5qi": prof["five_qi"],
                           "arp_priority": {"URLLC": 1, "eMBB": 5, "mMTC": 9}[s],
                           "session_ambr": {"uplink": f"{max(1, ambr / 4):.0f} Mbps", "downlink": f"{max(1, ambr):.0f} Mbps"},
                           "gbr_dl_mbps": gbr, "target_latency_ms": prof["target_latency_ms"]})
        cfg = {"variant": v + 1, "capacity_mbps": capacity_mbps, "slices": slices,
               "open5gs_amf_snippet": {"plmn_support": [{"plmn_id": {"mcc": 999, "mnc": 70},
                                                         "s_nssai": [{"sst": x["sst"], "sd": x["sd"]} for x in slices]}]},
               "source": "generated_ai"}
        cfg["validation"] = validate_slice_config(cfg)
        configs.append(cfg)
    return configs


def validate_slice_config(cfg: dict) -> dict:
    errors, warnings = [], []
    cap = cfg["capacity_mbps"]
    gbr = sum(s["gbr_dl_mbps"] for s in cfg["slices"])
    if gbr > cap:
        errors.append(f"Somme des GBR ({gbr} Mbps) > capacité ({cap} Mbps)")
    ssts = [s["sst"] for s in cfg["slices"]]
    if len(set(zip(ssts, [s["sd"] for s in cfg["slices"]]))) != len(ssts):
        errors.append("S-NSSAI dupliqué")
    for s in cfg["slices"]:
        if s["slice_type"] == "URLLC" and s["arp_priority"] != 1:
            warnings.append("URLLC devrait avoir la priorité ARP la plus haute")
        if s["slice_type"] == "URLLC" and s["gbr_dl_mbps"] <= 0:
            errors.append("URLLC sans débit garanti")
    return {"valid": not errors, "errors": errors, "warnings": warnings,
            "gbr_total_mbps": round(gbr, 1),
            "note": "Configuration proposée : validation humaine (équipe B) obligatoire avant application."}


def dumps(o):
    return json.dumps(o, indent=2, ensure_ascii=False)
