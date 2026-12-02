"""Construit les notebooks Kaggle à partir du code partagé backend/nexus_core.

    python tools/build_notebooks.py            # écrit kaggle/notebooks/*.ipynb
    python tools/build_notebooks.py --run      # exécute aussi chaque notebook en local (test)

Chaque notebook embarque une copie EXACTE de nexus_core : le code d'entraînement
Kaggle et le code d'inférence du backend sont donc identiques.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE = os.path.join(ROOT, "backend", "nexus_core")
OUT = os.path.join(ROOT, "kaggle", "notebooks")


def md(s):
    return ("markdown", textwrap.dedent(s).strip("\n"))


def code(s):
    return ("code", textwrap.dedent(s).strip("\n"))


def core_files():
    files = {}
    for f in sorted(os.listdir(CORE)):
        if f.endswith(".py"):
            files[f] = open(os.path.join(CORE, f), encoding="utf-8").read()
    return files


SETUP = code('''
# === 0. Configuration =========================================================
import os, sys, json, glob, warnings, shutil
warnings.filterwarnings("ignore")
ON_KAGGLE = os.path.exists("/kaggle/working")
WORK = "/kaggle/working" if ON_KAGGLE else os.path.abspath("kaggle_work")
OUT = os.path.join(WORK, "artifacts"); os.makedirs(OUT, exist_ok=True)

# Source des données :
#   "synthetic_demo" -> générées ici par le simulateur (aucun upload nécessaire)
#   "kaggle_dataset" -> CSV synthetic_*.csv uploadés comme Dataset Kaggle (Add Data)
#   "real_5g"        -> real_network_metrics.csv exporté par le collecteur de la VM
DATA_SOURCE = "synthetic_demo"
print("Kaggle:", ON_KAGGLE, "| WORK:", WORK, "| DATA_SOURCE:", DATA_SOURCE)
''')

DATA = code('''
# === 2. Chargement des données (même schéma quelle que soit la source) =======
import pandas as pd, numpy as np
import matplotlib
if not ON_KAGGLE: matplotlib.use("Agg")
import matplotlib.pyplot as plt
from nexus_core.generator import generate, slice_load_series
from nexus_core.schema import conform

def find_input(name):
    hits = glob.glob(f"/kaggle/input/**/{name}", recursive=True)
    return hits[0] if hits else None

if DATA_SOURCE == "synthetic_demo":
    DATA_DIR = os.path.join(WORK, "data")
    if not os.path.exists(os.path.join(DATA_DIR, "synthetic_network_metrics.csv")):
        manifest = generate(DATA_DIR, n_ue=30, steps=1200, seed=7)
        print("Dataset synthétique généré :", manifest["rows"])
    metrics = pd.read_csv(os.path.join(DATA_DIR, "synthetic_network_metrics.csv"))
    slice_load = pd.read_csv(os.path.join(DATA_DIR, "synthetic_slice_load.csv"))
elif DATA_SOURCE == "kaggle_dataset":
    metrics = pd.read_csv(find_input("synthetic_network_metrics.csv"))
    slice_load = pd.read_csv(find_input("synthetic_slice_load.csv"))
elif DATA_SOURCE == "real_5g":
    metrics = conform(pd.read_csv(find_input("real_network_metrics.csv")), source="real_5g")
    slice_load = slice_load_series(metrics)
else:
    raise ValueError(DATA_SOURCE)
metrics["timestamp"] = pd.to_datetime(metrics["timestamp"], utc=True)
print(metrics.shape, "| sources :", metrics["source"].value_counts().to_dict())
metrics.head()
''')

ZIP = code('''
# === Export : télécharger artifacts.zip (Output -> Download) puis le copier dans backend/artifacts/
shutil.make_archive(os.path.join(WORK, "artifacts"), "zip", OUT)
print(sorted(os.listdir(OUT)))
''')


def install_cell():
    files = core_files()
    body = "NEXUS_FILES = " + json.dumps(files, ensure_ascii=False) + "\n"
    body += textwrap.dedent('''
    # === 1. Code partagé nexus_core (copie exacte de backend/nexus_core) ==========
    pkg = os.path.join(WORK, "nexus_core"); os.makedirs(pkg, exist_ok=True)
    for _name, _src in NEXUS_FILES.items():
        with open(os.path.join(pkg, _name), "w", encoding="utf-8") as _f:
            _f.write(_src)
    if WORK not in sys.path: sys.path.insert(0, WORK)
    import nexus_core, sklearn
    print("nexus_core", nexus_core.__version__, "| scikit-learn", sklearn.__version__,
          "-> installer la MÊME version de scikit-learn sur la VM (voir README)")
    ''')
    return ("code", body)


NOTEBOOKS = {
    "A14_5G_Data_Exploration_and_Preprocessing": [
        md('''
        # Atelier 14 — Analyse et préparation des datasets 5G
        **Objectif :** produire un dataset propre, structuré et documenté, au **schéma commun** utilisé par
        tous les autres ateliers (24, 25, 26, 20, 23).

        | Étape | Contenu |
        |---|---|
        | 1 | Code partagé `nexus_core` |
        | 2 | Chargement (synthétique / dataset Kaggle / réel) |
        | 3 | Schéma commun + rapport qualité |
        | 4 | Nettoyage documenté |
        | 5 | Analyse exploratoire |
        | 6 | (option) intégration d'un dataset public QoS Kaggle |
        | 7 | Exports : `clean_network_metrics.csv`, `data_dictionary.md`, `data_quality_report.json` |

        > ⚠️ Les données `synthetic_demo` sont **simulées**. Elles ne doivent jamais être présentées comme des mesures réelles.
        '''),
        SETUP, "INSTALL", DATA,
        md("## 3. Schéma commun et rapport qualité"),
        code('''
        from nexus_core.schema import schema_as_json, quality_report, clean, COLUMNS
        schema = schema_as_json()
        pd.DataFrame(schema["columns"])[["name", "dtype", "unit", "description", "real_5g_origin"]]
        '''),
        code('''
        q_before = quality_report(metrics)
        print(json.dumps({k: q_before[k] for k in ["n_rows", "n_ue", "n_gnb", "period", "duplicates",
                                                    "missing_pct_total", "required_ok", "sources"]}, indent=2, default=str))
        '''),
        md("## 4. Nettoyage (journal des transformations conservé pour le rapport)"),
        code('''
        # Pour montrer le nettoyage, on injecte quelques défauts typiques d'une collecte réelle
        dirty = metrics.copy()
        rng = np.random.default_rng(0)
        idx = rng.choice(len(dirty), 500, replace=False)
        dirty.loc[idx[:250], "latency_ms"] = np.nan            # mesures ping perdues
        dirty.loc[idx[250:300], "rsrp_dbm"] = 0.0              # valeur aberrante hors bornes
        dirty = pd.concat([dirty, dirty.iloc[:100]])           # doublons
        clean_df, log = clean(dirty)
        for l in log: print("-", l)
        q_after = quality_report(clean_df)
        print("manquants avant/après : %.3f%% -> %.3f%%" % (quality_report(dirty)["missing_pct_total"], q_after["missing_pct_total"]))
        '''),
        md("## 5. Analyse exploratoire"),
        code('''
        fig, ax = plt.subplots(2, 3, figsize=(16, 8))
        for a, c in zip(ax.ravel(), ["latency_ms", "throughput_mbps", "jitter_ms", "packet_loss_pct", "rsrp_dbm", "cpu_pct"]):
            for s, g in clean_df.groupby("slice_type"):
                v = g[c].clip(upper=g[c].quantile(0.99))
                a.hist(v, bins=60, alpha=0.5, label=s, density=True)
            a.set_title(c); a.legend()
        plt.tight_layout(); plt.savefig(os.path.join(OUT, "a14_distributions.png"), dpi=110); plt.show()
        '''),
        code('''
        num = ["latency_ms", "jitter_ms", "throughput_mbps", "packet_loss_pct", "rsrp_dbm", "sinr_db",
               "cpu_pct", "mem_pct", "cell_load", "speed_mps"]
        corr = clean_df[num].corr()
        fig, ax = plt.subplots(figsize=(9, 7))
        im = ax.imshow(corr, cmap="coolwarm", vmin=-1, vmax=1)
        ax.set_xticks(range(len(num))); ax.set_xticklabels(num, rotation=60, ha="right")
        ax.set_yticks(range(len(num))); ax.set_yticklabels(num); plt.colorbar(im)
        for i in range(len(num)):
            for j in range(len(num)):
                ax.text(j, i, f"{corr.iloc[i, j]:.2f}", ha="center", va="center", fontsize=7)
        plt.title("Corrélations (données nettoyées)"); plt.tight_layout()
        plt.savefig(os.path.join(OUT, "a14_correlations.png"), dpi=110); plt.show()
        '''),
        code('''
        ts = clean_df.groupby([pd.Grouper(key="timestamp", freq="30s"), "slice_type"])["latency_ms"].mean().unstack()
        ts.plot(figsize=(14, 4), title="Latence moyenne par slice (30 s)"); plt.ylabel("ms")
        plt.savefig(os.path.join(OUT, "a14_latency_timeseries.png"), dpi=110); plt.show()
        print("Handovers :", int(clean_df.handover_event.sum()), "| taux de succès :",
              round(clean_df.loc[clean_df.handover_event == 1, "handover_success"].mean(), 3))
        print(clean_df.groupby("slice_type")[["latency_ms", "throughput_mbps", "packet_loss_pct"]].median())
        '''),
        md('''
        ## 6. (Option) Dataset public « 5G Quality of Service » (Kaggle)
        Ajoutez le dataset via **Add Data**. La fonction ci-dessous convertit ses colonnes
        (`Application_Type`, `Signal_Strength`, `Latency`, `Required_Bandwidth`, `Allocated_Bandwidth`)
        vers le schéma commun avec `source = kaggle_public`. Vérifiez la licence du dataset avant usage.
        '''),
        code('''
        import re
        def _num(x):
            m = re.search(r"-?\\d+(\\.\\d+)?", str(x)); return float(m.group()) if m else np.nan
        def _mbps(x):
            v = _num(x); return v / 1000 if "kbps" in str(x).lower() else v
        APP2SLICE = {"Video_Call": "eMBB", "Streaming": "eMBB", "Video_Streaming": "eMBB", "Online_Gaming": "URLLC",
                     "Voice_Call": "URLLC", "Emergency_Service": "URLLC", "IoT_Temperature": "mMTC",
                     "Background_Download": "eMBB", "Web_Browsing": "eMBB", "File_Download": "eMBB"}
        def map_qos_dataset(df):
            out = pd.DataFrame({
                "timestamp": pd.to_datetime(df.get("Timestamp"), errors="coerce"),
                "ue_id": df.get("User_ID", pd.Series(range(len(df)))).astype(str),
                "slice_type": df["Application_Type"].map(APP2SLICE).fillna("eMBB"),
                "rsrp_dbm": df["Signal_Strength"].map(_num),
                "latency_ms": df["Latency"].map(_num),
                "demand_mbps": df["Required_Bandwidth"].map(_mbps),
                "throughput_mbps": df["Allocated_Bandwidth"].map(_mbps)})
            out["timestamp"] = out["timestamp"].fillna(pd.Timestamp("2026-01-01"))
            return conform(out, source="kaggle_public")
        path = find_input("Quality of Service 5G.csv") or find_input("*QoS*.csv")
        if path:
            pub = map_qos_dataset(pd.read_csv(path)); print(pub.shape); display(pub.head())
            pub.to_csv(os.path.join(OUT, "kaggle_public_qos_conformed.csv"), index=False)
        else:
            print("Dataset public non ajouté : section ignorée (normal en mode synthetic_demo).")
        '''),
        md("## 7. Exports"),
        code('''
        clean_df.to_csv(os.path.join(OUT, "clean_network_metrics.csv"), index=False)
        with open(os.path.join(OUT, "network_metrics_schema.json"), "w") as f: json.dump(schema, f, indent=2, ensure_ascii=False)
        with open(os.path.join(OUT, "data_quality_report.json"), "w") as f:
            json.dump({"before": q_before, "after": q_after, "cleaning_log": log}, f, indent=2, default=str)
        lines = ["# Dictionnaire de données — 5G Nexus", "", f"Source : `{DATA_SOURCE}`", "",
                 "| Colonne | Type | Unité | Description | Origine réseau réel |", "|---|---|---|---|---|"]
        lines += [f"| {c['name']} | {c['dtype']} | {c['unit']} | {c['description']} | {c['real_5g_origin']} |" for c in schema["columns"]]
        open(os.path.join(OUT, "data_dictionary.md"), "w").write("\\n".join(lines))
        print("Exports OK")
        '''),
        ZIP,
    ],

    "A20_5G_Digital_Twin_Scenarios": [
        md('''
        # Atelier 20 — Digital Twin : scénarios et comparaison avec le réseau simulé
        Le jumeau numérique (`nexus_core.simulator`) reproduit topologie (3 gNB + cœur Open5GS), mobilité,
        canal radio, handovers A3, charge des cellules et QoS par slice. On fait varier **nombre d'UE**,
        **charge** et **vitesse**, puis on compare au réseau Open5GS/UERANSIM quand ses mesures sont disponibles.
        '''),
        SETUP, "INSTALL",
        code('''
        import pandas as pd, numpy as np
        import matplotlib
        if not ON_KAGGLE: matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from nexus_core.simulator import NetworkSimulator
        SCEN = [("baseline", 20, 1.0, 1.0), ("more_ues", 40, 1.0, 1.0), ("rush_hour", 30, 1.7, 1.0),
                ("high_mobility", 30, 1.0, 2.5), ("stress", 50, 2.0, 1.5)]
        rows = []
        for sid, n, lf, sf in SCEN:
            df = NetworkSimulator(n_ue=n, seed=3, load_factor=lf, speed_factor=sf, scenario_id=sid).run(300)
            for s, g in df.groupby("slice_type"):
                rows.append({"scenario": sid, "n_ue": n, "load_factor": lf, "speed_factor": sf, "slice": s,
                             "latency_mean_ms": g.latency_ms.mean(), "latency_p95_ms": g.latency_ms.quantile(.95),
                             "throughput_mbps": g.groupby("timestamp").throughput_mbps.sum().mean(),
                             "loss_pct": g.packet_loss_pct.mean(), "handovers": int(g.handover_event.sum()),
                             "ho_success": g.loc[g.handover_event == 1, "handover_success"].mean(),
                             "cpu_pct": g.cpu_pct.mean()})
        comp = pd.DataFrame(rows).round(3)
        comp.to_csv(os.path.join(OUT, "scenario_comparison.csv"), index=False)
        comp
        '''),
        code('''
        fig, ax = plt.subplots(1, 3, figsize=(17, 4))
        for a, m in zip(ax, ["latency_p95_ms", "throughput_mbps", "loss_pct"]):
            comp.pivot(index="scenario", columns="slice", values=m).plot.bar(ax=a, title=m)
        plt.tight_layout(); plt.savefig(os.path.join(OUT, "a20_scenarios.png"), dpi=110); plt.show()
        '''),
        md('''
        ## Comparaison jumeau ↔ réseau Open5GS/UERANSIM
        Ajoutez `real_network_metrics.csv` (exporté par le collecteur de la VM). On rejoue le jumeau avec le même
        nombre d'UE et la même répartition de slices, puis on compare les médianes par slice.
        '''),
        code('''
        from nexus_core.schema import conform
        p = (glob.glob("/kaggle/input/**/real_network_metrics.csv", recursive=True) or [None])[0]
        if p:
            real = conform(pd.read_csv(p), source="real_5g")
            n_ue = real.ue_id.nunique()
            mix = real.groupby("ue_id").slice_type.first().value_counts(normalize=True).reindex(["eMBB", "URLLC", "mMTC"]).fillna(0.01)
            twin = NetworkSimulator(n_ue=n_ue, seed=5, slice_mix=tuple(mix.values)).run(300)
            k = ["latency_ms", "jitter_ms", "throughput_mbps", "packet_loss_pct"]
            cmp = pd.concat({"real_5g": real.groupby("slice_type")[k].median(), "digital_twin": twin.groupby("slice_type")[k].median()}, axis=1)
            cmp.to_csv(os.path.join(OUT, "twin_vs_real.csv")); display(cmp)
        else:
            print("Pas encore de mesures réelles : à refaire quand l'équipe B fournit les métriques.")
        '''),
        ZIP,
    ],

    "A22_Classical_vs_Quantum_Optimization": [
        md('''
        # Atelier 22 — Optimisation classique vs quantique simulée (QAOA)
        Allocation de blocs de ressources entre **eMBB / URLLC / mMTC** formulée en **QUBO**, résolue par :
        exhaustif (optimum), glouton, recuit simulé, et **QAOA simulé** (vecteur d'état numpy + COBYLA).
        > La comparaison est honnête : sur un problème de 9 qubits, le classique exact est plus rapide.
        '''),
        SETUP, "INSTALL",
        code('''
        import pandas as pd, numpy as np
        import matplotlib
        if not ON_KAGGLE: matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from nexus_core.quantum import compare_solvers
        CASES = {"normal": {"eMBB": 120, "URLLC": 40, "mMTC": 15},
                 "congestion": {"eMBB": 160, "URLLC": 90, "mMTC": 40},
                 "urllc_peak": {"eMBB": 60, "URLLC": 140, "mMTC": 10}}
        all_rows, runs = [], {}
        for name, dem in CASES.items():
            r = compare_solvers(dem, capacity_mbps=250, block_mbps=50, p_layers=2, seed=1)
            runs[name] = r
            for x in r["results"]:
                all_rows.append({"case": name, "solver": x["solver"], "alloc": x["allocation_blocks"], "utility": x["utility"],
                                 "feasible": x["feasible"], "gap_%": x["gap_to_optimum_pct"], "time_ms": x["time_ms"],
                                 "utilization_%": x["resource_utilization_pct"]})
        res = pd.DataFrame(all_rows); res.to_csv(os.path.join(OUT, "quantum_classical_comparison.csv"), index=False)
        print("Qubits :", runs["normal"]["problem"]["n_qubits"]); res
        '''),
        code('''
        q = [x for x in runs["congestion"]["results"] if x["solver"].startswith("qaoa")][0]
        fig, ax = plt.subplots(1, 2, figsize=(14, 4))
        ax[0].plot(q["convergence"]); ax[0].set_title("Convergence QAOA (coût normalisé)"); ax[0].set_xlabel("évaluation")
        res.pivot(index="case", columns="solver", values="time_ms").plot.bar(ax=ax[1], logy=True, title="Temps (ms, log)")
        plt.tight_layout(); plt.savefig(os.path.join(OUT, "a22_qaoa.png"), dpi=110); plt.show()
        print("Probabilité de l'état optimal :", q["optimal_state_probability"], "| ratio d'approximation :", q["approximation_ratio"])
        '''),
        md("### (Option) même problème avec Qiskit\nDécommentez si vous voulez montrer l'implémentation Qiskit (Internet activé sur Kaggle)."),
        code('''
        # !pip -q install qiskit qiskit-optimization
        # from qiskit_optimization import QuadraticProgram  ... (Q = runs["normal"]["problem"]["qubo_matrix"])
        with open(os.path.join(OUT, "quantum_runs.json"), "w") as f: json.dump(runs, f, indent=1, default=str)
        '''),
        ZIP,
    ],

    "A23_Generative_5G_Data": [
        md('''
        # Atelier 23 — IA générative : datasets et configurations
        Méthode : **copule gaussienne conditionnelle par slice** (marges empiriques + corrélations).
        Validation : test KS, corrélations, contraintes physiques, diversité. Configurations de slices
        Open5GS générées **puis validées** (jamais appliquées automatiquement).
        '''),
        SETUP, "INSTALL", DATA,
        code('''
        from nexus_core.generative import (GaussianCopulaGenerator, validate, generate_ue_profiles,
                                           generate_traffic, generate_slice_config, DEFAULT_GEN_COLUMNS)
        gen = GaussianCopulaGenerator(seed=0).fit(metrics)
        synth = gen.sample(20000)
        print("Corrections de contraintes :", synth.attrs.get("constraint_corrections"))
        val = validate(metrics, synth)
        print({k: val[k] for k in ["mean_ks", "corr_mean_abs_error", "violation_rate", "duplicate_rate", "representativeness_score", "verdict"]})
        pd.DataFrame(val["columns"]).T
        '''),
        code('''
        fig, ax = plt.subplots(2, 5, figsize=(20, 7))
        real_n = metrics[metrics.is_anomaly == 0]
        for a, c in zip(ax.ravel(), DEFAULT_GEN_COLUMNS):
            hi = real_n[c].quantile(.99)
            a.hist(real_n[c].clip(upper=hi), bins=50, alpha=.5, density=True, label="réel/simulé")
            a.hist(synth[c].clip(upper=hi), bins=50, alpha=.5, density=True, label="généré")
            a.set_title(f"{c}  KS={val['columns'][c]['ks_stat']}"); a.legend(fontsize=7)
        plt.tight_layout(); plt.savefig(os.path.join(OUT, "a23_real_vs_synthetic.png"), dpi=110); plt.show()
        '''),
        code('''
        ue = generate_ue_profiles(200, seed=1); tr = generate_traffic(ue.head(50), 300, seed=1)
        cfgs = generate_slice_config(capacity_mbps=1200, n_variants=3, seed=2)
        synth.to_csv(os.path.join(OUT, "generated_network_metrics.csv"), index=False)
        ue.to_csv(os.path.join(OUT, "generated_ue_profiles.csv"), index=False)
        tr.to_csv(os.path.join(OUT, "generated_traffic.csv"), index=False)
        with open(os.path.join(OUT, "generated_slice_config.json"), "w") as f: json.dump(cfgs, f, indent=2)
        with open(os.path.join(OUT, "synthetic_data_validation.json"), "w") as f: json.dump(val, f, indent=1)
        for c in cfgs: print("variante", c["variant"], c["validation"])
        '''),
        ZIP,
    ],

    "A24_Handover_Prediction": [
        md('''
        # Atelier 24 — Prédiction des handovers
        **Cible :** `handover_soon` = un handover aura lieu dans les **5 prochaines secondes**.
        **Features :** RSRP serveuse/voisine, écart, pentes, SINR, vitesse, charge cellule.
        **Validation :** séparation par (scénario, UE) — aucun UE vu à l'entraînement n'est dans le test (pas de fuite temporelle).
        Modèles comparés : baseline règle, régression logistique, Random Forest, HistGradientBoosting, XGBoost (si dispo).
        '''),
        SETUP, "INSTALL", DATA,
        code('''
        from nexus_core.training import train_handover, save
        from nexus_core.features import handover_features, HANDOVER_FEATURES
        pipe, meta = train_handover(metrics, data_source=DATA_SOURCE)
        print("Modèle retenu :", meta["model_name"], "| seuil :", round(meta["threshold"], 3))
        pd.DataFrame(meta["comparison"]).T[["precision", "recall", "f1", "roc_auc", "false_positive_rate"]]
        '''),
        code('''
        from sklearn.metrics import roc_curve, ConfusionMatrixDisplay
        feat = handover_features(metrics)
        from nexus_core.training import _split_groups
        _, test = _split_groups(feat)
        p = pipe.predict_proba(test[HANDOVER_FEATURES])[:, 1]; yhat = (p >= meta["threshold"]).astype(int)
        fig, ax = plt.subplots(1, 3, figsize=(18, 4.5))
        ConfusionMatrixDisplay.from_predictions(test["handover_soon"], yhat, ax=ax[0]); ax[0].set_title("Matrice de confusion (test)")
        fpr, tpr, _ = roc_curve(test["handover_soon"], p); ax[1].plot(fpr, tpr); ax[1].plot([0, 1], [0, 1], "--"); ax[1].set_title(f"ROC AUC={meta['metrics'].get('roc_auc')}")
        u = test[test.ue_id == test.loc[test.handover_event == 1, "ue_id"].iloc[0]].head(400)
        pu = pipe.predict_proba(u[HANDOVER_FEATURES])[:, 1]
        ax[2].plot(range(len(u)), pu, label="P(handover ≤5s)"); ax[2].vlines(np.where(u.handover_event == 1)[0], 0, 1, colors="r", label="handover observé")
        ax[2].legend(); ax[2].set_title("Prédiction vs réalité (1 UE)")
        plt.tight_layout(); plt.savefig(os.path.join(OUT, "a24_evaluation.png"), dpi=110); plt.show()
        '''),
        md("### Analyse des erreurs et impact QoS"),
        code('''
        test = test.assign(p=p, pred=yhat)
        fn = test[(test.handover_soon == 1) & (test.pred == 0)]; fp = test[(test.handover_soon == 0) & (test.pred == 1)]
        print("Faux négatifs :", len(fn), "| vitesse médiane", fn.speed_mps.median(), "| écart RSRP médian", fn.rsrp_delta.median())
        print("Faux positifs :", len(fp), "| écart RSRP médian", fp.rsrp_delta.median(), "(UE en bord de cellule qui ne basculent pas)")
        q = metrics.assign(w=metrics.groupby("ue_id").handover_event.transform(lambda s: s.rolling(5, min_periods=1, center=True).max()))
        print("Latence médiane autour d'un handover vs hors handover :")
        print(q.groupby("w")[["latency_ms", "packet_loss_pct"]].median())
        '''),
        code('''
        save(pipe, meta, OUT, "handover_pipeline")
        print(json.dumps(meta["metrics"], indent=1))
        '''),
        ZIP,
    ],

    "A25_5G_Anomaly_Detection": [
        md('''
        # Atelier 25 — Détection d'anomalies réseau
        Features **mesurables sur le réseau réel** (ping, iperf3, psutil) : latence, gigue, pertes, débit,
        ratio débit/demande, ratio latence/cible slice, CPU, mémoire, slice.
        * **Isolation Forest** (non supervisé, entraîné sur trafic normal) → score d'anomalie + seuil.
        * **LOF** (comparaison) et **Random Forest supervisé** (type d'anomalie, si labels disponibles).
        > Une anomalie est un comportement atypique, **pas une attaque confirmée**.
        '''),
        SETUP, "INSTALL", DATA,
        code('''
        from nexus_core.training import train_anomaly, save, _split_groups
        from nexus_core.features import anomaly_features, ANOMALY_NUM_FEATURES, ANOMALY_CAT_FEATURES
        iso, iso_meta, clf, clf_meta = train_anomaly(metrics, data_source=DATA_SOURCE)
        pd.DataFrame(iso_meta["comparison"]).T[["precision", "recall", "f1", "roc_auc", "false_positive_rate"]]
        '''),
        code('''
        if clf_meta: display(pd.DataFrame(clf_meta["per_class"]).T)
        F = ANOMALY_NUM_FEATURES + ANOMALY_CAT_FEATURES
        d = anomaly_features(metrics); _, test = _split_groups(d)
        s = -iso.decision_function(test[F])
        fig, ax = plt.subplots(1, 2, figsize=(15, 4))
        ax[0].hist(s[test.is_anomaly == 0], bins=80, alpha=.6, density=True, label="normal")
        ax[0].hist(s[test.is_anomaly == 1], bins=80, alpha=.6, density=True, label="anomalie")
        ax[0].axvline(iso_meta["threshold"], color="k", ls="--", label="seuil"); ax[0].legend(); ax[0].set_title("Score Isolation Forest")
        full = anomaly_features(metrics[metrics.scenario_id == metrics.scenario_id.iloc[0]])
        full["score"] = -iso.decision_function(full[F])
        tl = full.groupby(pd.Grouper(key="timestamp", freq="10s")).agg(score=("score", "max"), lab=("is_anomaly", "max"))
        ax[1].plot(tl.index, tl.score, label="score max (10 s)"); ax[1].fill_between(tl.index, 0, tl.lab * tl.score.max(), alpha=.2, color="r", label="anomalie injectée")
        ax[1].axhline(iso_meta["threshold"], color="k", ls="--"); ax[1].legend(); ax[1].set_title("Timeline")
        plt.tight_layout(); plt.savefig(os.path.join(OUT, "a25_evaluation.png"), dpi=110); plt.show()
        '''),
        md('''
        ### (Option) NetsLab 5G O-RAN IDD (DoS/DDoS réels de banc d'essai)
        Ajoutez le dataset via **Add Data**, inspectez les colonnes puis mappez-les vers le schéma
        (`latency_ms`, `throughput_mbps`, `packet_loss_pct`, …) avec `conform(...)` avant d'appeler `train_anomaly`.
        '''),
        code('''
        nl = glob.glob("/kaggle/input/**/*oran*/*.csv", recursive=True) + glob.glob("/kaggle/input/netslab*/**/*.csv", recursive=True)
        print(nl[:10] if nl else "NetsLab non ajouté : section ignorée.")
        if nl: print(pd.read_csv(nl[0], nrows=5).columns.tolist())
        '''),
        code('''
        save(iso, iso_meta, OUT, "anomaly_pipeline")
        if clf is not None: save(clf, clf_meta, OUT, "anomaly_classifier")
        # Rapport d'alertes (exemple)
        alerts = full[full.score >= iso_meta["threshold"]][["timestamp", "ue_id", "slice_type", "latency_ms", "packet_loss_pct", "cpu_pct", "score", "anomaly_type"]]
        alerts.to_csv(os.path.join(OUT, "anomaly_alerts_sample.csv"), index=False); print(len(alerts), "alertes")
        '''),
        ZIP,
    ],

    "A26_Dynamic_Resource_Optimization": [
        md('''
        # Atelier 26 — Optimisation dynamique des ressources
        1. **Prédire** la demande de chaque slice 30 s à l'avance (comparaison avec la baseline de persistance).
        2. **Optimiser** l'allocation sous contraintes (programmation linéaire HiGHS : capacité, minimum garanti, priorités).
        3. **Comparer avant/après** dans le Digital Twin avec la même graine.
        '''),
        SETUP, "INSTALL", DATA,
        code('''
        from nexus_core.training import train_demand, save
        from nexus_core.features import demand_features, DEMAND_FEATURES, DEMAND_CAT
        dpipe, dmeta = train_demand(slice_load, data_source=DATA_SOURCE)
        print("Modèle retenu :", dmeta["model_name"]); pd.DataFrame(dmeta["comparison"]).T
        '''),
        code('''
        f = demand_features(slice_load); f["pred"] = dpipe.predict(f[DEMAND_FEATURES + DEMAND_CAT]).clip(min=0)
        sc = f.scenario_id.iloc[0]
        fig, ax = plt.subplots(1, 3, figsize=(18, 4))
        for a, s in zip(ax, ["eMBB", "URLLC", "mMTC"]):
            g = f[(f.scenario_id == sc) & (f.slice_type == s)]
            a.plot(g.timestamp, g.target_next_demand, label="réel t+30s"); a.plot(g.timestamp, g.pred, label="prédit"); a.set_title(s); a.legend()
        plt.tight_layout(); plt.savefig(os.path.join(OUT, "a26_demand_prediction.png"), dpi=110); plt.show()
        '''),
        code('''
        from nexus_core.optimizer import optimize_allocation, evaluate_before_after
        last = f.sort_values("timestamp").groupby("slice_type").tail(1).set_index("slice_type")["pred"].to_dict()
        rec = optimize_allocation(last, capacity_mbps=1200)
        print(json.dumps(rec, indent=1))
        ev = evaluate_before_after({"eMBB": 1/3, "URLLC": 1/3, "mMTC": 1/3}, rec["allocation_share"], n_ue=40, steps=240, load_factor=1.4)
        pd.concat({"avant": pd.DataFrame(ev["before"]).T, "après": pd.DataFrame(ev["after"]).T}, axis=1)
        '''),
        code('''
        print(json.dumps(ev["gain"], indent=1))
        save(dpipe, dmeta, OUT, "resource_prediction_pipeline")
        with open(os.path.join(OUT, "optimization_before_after.json"), "w") as fo: json.dump({"recommendation": rec, "evaluation": ev}, fo, indent=1)
        '''),
        ZIP,
    ],
}


ORDER = ["A14", "A20", "A22", "A23", "A24", "A25", "A26"]
NEEDS_DATA = {"A14", "A23", "A24", "A25", "A26"}
TITLES = {"A14": "Analyse et préparation des datasets", "A20": "Digital Twin : scénarios",
          "A22": "Optimisation classique vs quantique", "A23": "IA générative",
          "A24": "Prédiction des handovers", "A25": "Détection d'anomalies", "A26": "Optimisation dynamique des ressources"}


def _guard(src, key):
    """Indente une cellule sous `if "<key>" in RUN:` ; la dernière expression passe par display()."""
    import ast
    lines = src.splitlines()
    try:
        tree = ast.parse(src)
        last = tree.body[-1] if tree.body else None
        prev_end = tree.body[-2].end_lineno if len(tree.body) > 1 else 0
        if isinstance(last, ast.Expr) and last.col_offset == 0 and prev_end < last.lineno \
                and not (isinstance(last.value, ast.Call) and
                                               getattr(last.value.func, "id", "") in ("print", "display")):
            start, end = last.lineno - 1, last.end_lineno
            lines[start:end] = ["display(" + "\n".join(lines[start:end]) + ")"]
    except SyntaxError:
        pass
    body = "\n".join(("    " + l) if l.strip() else l for l in "\n".join(lines).splitlines())
    return f'if "{key}" in RUN:\n' + body


def combined_cells():
    setup = SETUP[1].replace('DATA_SOURCE = "synthetic_demo"', 'DATA_SOURCE = "synthetic_demo"\n\n'
        '# Ateliers à exécuter : retirer ceux qu\'on ne veut pas relancer\n'
        'RUN = ["A14", "A20", "A22", "A23", "A24", "A25", "A26"]')
    setup = setup.replace('print("Kaggle:", ON_KAGGLE,', 'import time\nTIMES = {}\nprint("RUN =", RUN)\nprint("Kaggle:", ON_KAGGLE,')
    cells = [md('''
        # 5G Nexus Intelligence — tous les ateliers de la partie C (14, 20, 22, 23, 24, 25, 26)
        Un seul notebook, une section par atelier. **Choisir les ateliers à lancer avec `RUN` (cellule 0)**, puis *Run All* :
        les sections absentes de `RUN` sont ignorées. Tous les livrables vont dans `artifacts/` → un seul `artifacts.zip` à la fin.

        | Section | Atelier | Livrables |
        |---|---|---|
        | A14 | Datasets | `clean_network_metrics.csv`, `data_dictionary.md`, `data_quality_report.json` |
        | A20 | Digital Twin | `scenario_comparison.csv`, `twin_vs_real.csv` |
        | A22 | Quantique | `quantum_classical_comparison.csv`, `quantum_runs.json` |
        | A23 | Génératif | `generated_*.csv`, `generated_slice_config.json`, `synthetic_data_validation.json` |
        | A24 | Handover | `handover_pipeline.joblib` + metadata |
        | A25 | Anomalies | `anomaly_pipeline.joblib`, `anomaly_classifier.joblib` + metadata |
        | A26 | Optimisation | `resource_prediction_pipeline.joblib`, `optimization_before_after.json` |

        > ⚠️ En mode `synthetic_demo`, les résultats portent sur des données **simulées**.
        '''), ("code", setup), "INSTALL",
        ("code", "if NEEDS_DATA & set(RUN):\n" + "\n".join(("    " + l) if l.strip() else l for l in DATA[1].splitlines()[:-1])
         + "\n    display(metrics.head())\nelse:\n    import pandas as pd, numpy as np\n    import matplotlib\n"
         "    if not ON_KAGGLE: matplotlib.use(\"Agg\")\n    import matplotlib.pyplot as plt")]
    cells[-1] = ("code", "NEEDS_DATA = " + repr(sorted(NEEDS_DATA)) + "\nNEEDS_DATA = set(NEEDS_DATA)\n" + cells[-1][1])
    for key in ORDER:
        name = next(n for n in NOTEBOOKS if n.startswith(key + "_"))
        body = [c for c in NOTEBOOKS[name] if c not in ("INSTALL", SETUP, DATA, ZIP)]
        cells.append(md(f"---\n# {key} — {TITLES[key]}\n*Exécuté seulement si `\"{key}\"` est dans `RUN`.*"))
        cells.append(("code", f'if "{key}" in RUN:\n    TIMES["{key}"] = time.time()\n    print("▶ {key} — {TITLES[key]}")'))
        for i, c in enumerate(body):
            if i == 0 and c[0] == "markdown":   # l'en-tête du notebook individuel devient l'intro de section
                cells.append(("markdown", c[1].replace("# Atelier", "## Atelier", 1)))
            elif c[0] == "markdown":
                cells.append(c)
            else:
                cells.append(("code", _guard(c[1], key)))
        cells.append(("code", f'if "{key}" in RUN:\n    TIMES["{key}"] = round(time.time() - TIMES["{key}"], 1)\n'
                              f'    print("✔ {key} terminé en", TIMES["{key}"], "s")'))
    cells.append(md("---\n# Export final"))
    cells.append(code('''
        shutil.make_archive(os.path.join(WORK, "artifacts"), "zip", OUT)
        print("Durées (s) :", TIMES)
        print("Fichiers :", sorted(os.listdir(OUT)))
        print("-> Output : télécharger artifacts.zip et le décompresser dans backend/artifacts/")
        '''))
    return cells


def build(run=False):
    os.makedirs(OUT, exist_ok=True)
    inst = install_cell()
    allnb = dict(NOTEBOOKS)
    allnb["5G_Nexus_All_Workshops"] = combined_cells()
    for name, cells in allnb.items():
        nb_cells = []
        for c in cells:
            if c == "INSTALL":
                c = inst
            typ, src = c
            cell = {"cell_type": typ, "metadata": {}, "source": src.splitlines(keepends=True)}
            if typ == "code":
                cell.update({"execution_count": None, "outputs": []})
            nb_cells.append(cell)
        nb = {"cells": nb_cells, "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
                                              "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
        path = os.path.join(OUT, name + ".ipynb")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(nb, f, indent=1, ensure_ascii=False)
        print("écrit", path)
        if run:
            script = "def display(*a):\n    [print(x) for x in a]\n\n" + "\n\n".join(
                "".join(c["source"]).replace("!pip", "# !pip") for c in nb_cells if c["cell_type"] == "code")
            sp = os.path.join("/tmp", name + ".py")
            open(sp, "w").write(script)
            r = subprocess.run([sys.executable, sp], cwd="/tmp", capture_output=True, text=True)
            print("   exécution :", "OK" if r.returncode == 0 else "ÉCHEC\n" + r.stderr[-3000:])


if __name__ == "__main__":
    build(run="--run" in sys.argv)
