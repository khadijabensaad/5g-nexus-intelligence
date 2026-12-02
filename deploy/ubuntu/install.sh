#!/usr/bin/env bash
# Installation de 5G Nexus Intelligence sur Ubuntu 22.04 (VirtualBox).
#   bash deploy/ubuntu/install.sh                 # installation complète + service systemd
#   bash deploy/ubuntu/install.sh --no-frontend   # si frontend/dist a été compilé sur Windows et copié
#   bash deploy/ubuntu/install.sh --offline       # pip depuis ./wheels (VM sans Internet)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
BUILD_FRONT=1; OFFLINE=0
for a in "$@"; do
  case $a in --no-frontend) BUILD_FRONT=0 ;; --offline) OFFLINE=1 ;; esac
done
echo "==> Projet : $ROOT"

if [ "$OFFLINE" = 0 ]; then
  sudo apt-get update
  sudo apt-get install -y python3 python3-venv python3-pip curl iputils-ping iperf3 sqlite3
fi

echo "==> Backend Python (venv)"
cd "$ROOT/backend"
python3 -m venv .venv
. .venv/bin/activate
pip install --upgrade pip wheel
if [ "$OFFLINE" = 1 ]; then
  pip install --no-index --find-links "$ROOT/wheels" -r requirements.txt
else
  pip install -r requirements.txt
fi
[ -f .env ] || cp .env.example .env

echo "==> Données synthétiques + modèles (si artefacts Kaggle absents)"
[ -f "$ROOT/data/synthetic/synthetic_network_metrics.csv" ] || python -m nexus_core.generator --out "$ROOT/data/synthetic"
if [ ! -f artifacts/handover_pipeline.joblib ]; then
  python -m nexus_core.training --data "$ROOT/data/synthetic" --out artifacts
fi
python -m pytest -q tests 2>/dev/null || python tests/test_core.py
deactivate

if [ "$BUILD_FRONT" = 1 ]; then
  echo "==> Frontend React (Node 20)"
  NODE_MAJOR=$(node -v 2>/dev/null | sed -E 's/v([0-9]+).*/\1/' || echo 0)
  if [ "${NODE_MAJOR:-0}" -lt 18 ]; then
    curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
    sudo apt-get install -y nodejs
  fi
  cd "$ROOT/frontend"
  npm install
  npm run build
fi
[ -f "$ROOT/frontend/dist/index.html" ] || echo "!! frontend/dist absent : compiler sur Windows (npm run build) et copier le dossier dist/"

echo "==> Service systemd nexus-backend"
sudo tee /etc/systemd/system/nexus-backend.service >/dev/null <<EOF
[Unit]
Description=5G Nexus Intelligence (FastAPI + React)
After=network-online.target
Wants=network-online.target

[Service]
User=$USER
WorkingDirectory=$ROOT/backend
EnvironmentFile=-$ROOT/backend/.env
ExecStart=$ROOT/backend/.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1
Restart=on-failure
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now nexus-backend
if command -v ufw >/dev/null && sudo ufw status | grep -q active; then sudo ufw allow 8000/tcp; fi

sleep 4
curl -s http://127.0.0.1:8000/api/health && echo
echo
echo "Application : http://$(hostname -I | awk '{print $1}'):8000   (docs API : /docs)"
echo "Logs        : journalctl -u nexus-backend -f"
