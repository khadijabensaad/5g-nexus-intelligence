"""Chargement des modèles exportés depuis Kaggle (backend/artifacts/).

Si un artefact manque (ex : première installation sur la VM sans Internet),
le backend génère le dataset synthétique et ré-entraîne localement avec
EXACTEMENT le même code (nexus_core.training) — l'application reste autonome.
"""
from __future__ import annotations

import json
import logging
import threading
import warnings
from pathlib import Path

import joblib
import sklearn

from nexus_core import training
from nexus_core.generator import generate

log = logging.getLogger("nexus.models")

MODEL_FILES = {
    "handover": "handover_pipeline",
    "anomaly": "anomaly_pipeline",
    "anomaly_classifier": "anomaly_classifier",
    "demand": "resource_prediction_pipeline",
}


class ModelRegistry:
    def __init__(self, artifacts_dir: Path, data_dir: Path):
        self.dir = Path(artifacts_dir)
        self.data_dir = Path(data_dir)
        self.models: dict = {}
        self.meta: dict = {}
        self.errors: dict = {}
        self.status = "init"
        self.lock = threading.RLock()

    def load(self):
        with self.lock:
            self.models, self.meta, self.errors = {}, {}, {}
            for key, stem in MODEL_FILES.items():
                p, m = self.dir / f"{stem}.joblib", self.dir / f"{stem}.metadata.json"
                if not p.exists():
                    self.errors[key] = "artefact absent"
                    continue
                try:
                    with warnings.catch_warnings(record=True) as w:
                        warnings.simplefilter("always")
                        self.models[key] = joblib.load(p)
                        for step in getattr(self.models[key], "named_steps", {}).values():
                            if hasattr(step, "n_jobs"):
                                step.n_jobs = 1   # inférence temps réel : pas de pool de threads
                        if any("InconsistentVersionWarning" in str(x.category) for x in w):
                            self.errors[key] = "version scikit-learn différente de Kaggle (voir README)"
                    self.meta[key] = json.loads(m.read_text(encoding="utf-8")) if m.exists() else {}
                except Exception as e:  # pragma: no cover
                    self.errors[key] = f"chargement impossible: {e}"
            self.status = "ready" if {"handover", "anomaly", "demand"} <= set(self.models) else "incomplete"
        return self.status

    def train_locally(self, source="synthetic_demo"):
        self.status = "training"
        syn = self.data_dir / "synthetic"
        if not (syn / "synthetic_network_metrics.csv").exists():
            log.info("Génération du dataset synthétique dans %s", syn)
            generate(str(syn))
        log.info("Entraînement local des modèles (repli si artefacts Kaggle absents)")
        training.train_all(str(syn), str(self.dir), source)
        return self.load()

    def ensure(self, auto_train=True):
        st = self.load()
        if st != "ready" and auto_train:
            try:
                st = self.train_locally()
            except Exception as e:  # pragma: no cover
                log.exception("entraînement local échoué")
                self.status = f"error: {e}"
        return self.status

    def get(self, key):
        return self.models.get(key), self.meta.get(key, {})

    def info(self):
        out = {"status": self.status, "runtime_sklearn": sklearn.__version__, "artifacts_dir": str(self.dir),
               "models": {}}
        for key in MODEL_FILES:
            md = self.meta.get(key, {})
            out["models"][key] = {"loaded": key in self.models, "name": md.get("model_name"),
                                  "workshop": md.get("workshop"), "trained_at": md.get("trained_at"),
                                  "data_nature": md.get("data_nature"), "dataset_provenance": md.get("dataset_provenance"),
                                  "trained_sklearn": md.get("sklearn_version"), "metrics": md.get("metrics"),
                                  "threshold": md.get("threshold"), "error": self.errors.get(key)}
        return out
