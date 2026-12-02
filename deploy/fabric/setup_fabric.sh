#!/usr/bin/env bash
# Atelier 21 — Déploie Hyperledger Fabric (test-network) + chaincode nexusevents sur Ubuntu 22.04.
# Prérequis : Internet sur la VM (images Docker Fabric), ~4 Go RAM libres.
# Usage : bash deploy/fabric/setup_fabric.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
FABRIC_DIR="${FABRIC_SAMPLES_DIR:-$HOME/fabric-samples}"
CC_PATH="$ROOT/blockchain/chaincode/nexus-events"

echo "==> Docker, jq, Node 18+"
if ! command -v docker >/dev/null; then
  sudo apt-get update && sudo apt-get install -y docker.io docker-compose-v2 jq curl git
  sudo usermod -aG docker "$USER"
  echo "!! Déconnectez-vous / reconnectez-vous (groupe docker), puis relancez ce script."; exit 0
fi
command -v jq >/dev/null || sudo apt-get install -y jq

echo "==> fabric-samples + binaires + images (version 2.5)"
if [ ! -d "$FABRIC_DIR" ]; then
  cd "$(dirname "$FABRIC_DIR")"
  curl -sSLO https://raw.githubusercontent.com/hyperledger/fabric/main/scripts/install-fabric.sh
  chmod +x install-fabric.sh
  ./install-fabric.sh --fabric-version 2.5.10 docker samples binary
fi

echo "==> Réseau de test + canal mychannel"
cd "$FABRIC_DIR/test-network"
./network.sh down || true
./network.sh up createChannel -c mychannel -ca

echo "==> Déploiement du chaincode nexusevents (JavaScript)"
./network.sh deployCC -ccn nexusevents -ccp "$CC_PATH" -ccl javascript -c mychannel

cat <<EOF

Fabric prêt. Dans backend/.env :
  NEXUS_BLOCKCHAIN_MODE=fabric
  FABRIC_SAMPLES_DIR=$FABRIC_DIR
  FABRIC_CHANNEL=mychannel
  FABRIC_CHAINCODE=nexusevents
puis : sudo systemctl restart nexus-backend

Test manuel :
  export PATH=$FABRIC_DIR/bin:\$PATH FABRIC_CFG_PATH=$FABRIC_DIR/config
  source $FABRIC_DIR/test-network/scripts/envVar.sh && setGlobals 1   # (ou variables CORE_PEER_* Org1)
  peer chaincode query -C mychannel -n nexusevents -c '{"function":"GetAllEvents","Args":[]}'
EOF
