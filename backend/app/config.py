"""Configuration par variables d'environnement (fichier backend/.env optionnel).

Les mêmes valeurs fonctionnent sur Windows (dev) et sur la VM Ubuntu 22.04 :
seules les adresses IP du réseau VirtualBox changent.
"""
from __future__ import annotations

import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent


def _load_dotenv(path: Path):
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv(BACKEND_DIR / ".env")


def _env(k, d):
    return os.environ.get(k, d)


class Settings:
    # synthetic_demo : fake metrics du Digital Twin | real_5g : métriques envoyées par le collecteur
    data_source: str = _env("NEXUS_DATA_SOURCE", "synthetic_demo")
    data_dir: Path = Path(_env("NEXUS_DATA_DIR", str(ROOT_DIR / "data")))
    artifacts_dir: Path = Path(_env("NEXUS_ARTIFACTS_DIR", str(BACKEND_DIR / "artifacts")))
    db_path: Path = Path(_env("NEXUS_DB_PATH", str(BACKEND_DIR / "nexus.db")))
    frontend_dist: Path = Path(_env("NEXUS_FRONTEND_DIST", str(ROOT_DIR / "frontend" / "dist")))
    topology_file: str | None = _env("NEXUS_TOPOLOGY_FILE", "") or None          # démonstration (simulateur)
    real_topology_file: str | None = _env("NEXUS_REAL_TOPOLOGY_FILE",
                                          str(ROOT_DIR / "data" / "topology_lab_real.json")) or None

    sim_n_ue: int = int(_env("NEXUS_SIM_UES", "24"))
    tick_seconds: float = float(_env("NEXUS_TICK_SECONDS", "1.0"))
    auto_train: bool = _env("NEXUS_AUTO_TRAIN", "1") == "1"   # entraîne localement si artefacts absents

    # Blockchain : local (chaîne de hash SQLite) | fabric (Hyperledger Fabric via peer CLI)
    blockchain_mode: str = _env("NEXUS_BLOCKCHAIN_MODE", "local")
    fabric_samples_dir: str = _env("FABRIC_SAMPLES_DIR", str(Path.home() / "fabric-samples"))
    fabric_channel: str = _env("FABRIC_CHANNEL", "nexuschannel")
    fabric_chaincode: str = _env("FABRIC_CHAINCODE", "nexusevents")
    # politique déclarée au déploiement (deploy/fabric/setup_fabric.sh) : les deux organisations endossent
    fabric_policy: str = _env("FABRIC_POLICY", "AND('Org1MSP.peer','Org2MSP.peer')")

    # Atelier 27 : application d'une règle sur le laboratoire réel = script nftables exporté,
    # jamais appliqué automatiquement par le backend.
    security_dos_mbps: float = float(_env("NEXUS_SECURITY_DOS_MBPS", "200"))

    # API de l'équipe A/B autorisée à appliquer une allocation (vide = simulation uniquement)
    apply_api_url: str = _env("NEXUS_APPLY_API_URL", "")
    apply_api_token: str = _env("NEXUS_APPLY_API_TOKEN", "")
    ingest_token: str = _env("NEXUS_INGEST_TOKEN", "")   # protège /api/ingest/* si défini

    capacity_mbps: float = float(_env("NEXUS_CAPACITY_MBPS", "1200"))
    cors_origins: list[str] = [o.strip() for o in _env("NEXUS_CORS_ORIGINS", "*").split(",") if o.strip()]


settings = Settings()
