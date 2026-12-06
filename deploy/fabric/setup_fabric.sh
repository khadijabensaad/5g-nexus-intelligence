#!/usr/bin/env bash
# Atelier 21 — Réseau Hyperledger Fabric 2.5 privé pour 5G Nexus (VM Ubuntu 22.04)
#   Org1MSP  : peer0.org1.example.com:7051 + CA
#   Org2MSP  : peer0.org2.example.com:9051 + CA
#   Orderer  : orderer.example.com:7050 (Raft)
#   Canal    : nexuschannel   |  Chaincode : nexusevents (JavaScript)
#   Politique d'endossement : AND('Org1MSP.peer','Org2MSP.peer')  -> les DEUX organisations signent
# Prérequis : Internet sur la VM (images Docker), 4 Go de RAM libres, Docker.
# Usage : bash deploy/fabric/setup_fabric.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
FABRIC_DIR="${FABRIC_SAMPLES_DIR:-$HOME/fabric-samples}"
CHANNEL="${FABRIC_CHANNEL:-nexuschannel}"
CC_NAME="${FABRIC_CHAINCODE:-nexusevents}"
CC_POLICY="${FABRIC_POLICY:-AND('Org1MSP.peer','Org2MSP.peer')}"
CC_PATH="$ROOT/blockchain/chaincode/nexus-events"
LOG_DIR="$ROOT/docs/proofs/fabric/setup-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$LOG_DIR"
exec > >(tee "$LOG_DIR/setup.log") 2>&1

echo "==> 1/5 Docker, jq, curl"
if ! command -v docker >/dev/null; then
  sudo apt-get update && sudo apt-get install -y docker.io docker-compose-v2 jq curl git
  sudo usermod -aG docker "$USER"
  echo "!! Déconnectez-vous puis reconnectez-vous (groupe docker), puis relancez ce script."; exit 0
fi
command -v jq >/dev/null || sudo apt-get install -y jq

echo "==> 2/5 fabric-samples, binaires et images 2.5"
if [ ! -d "$FABRIC_DIR/test-network" ]; then
  mkdir -p "$(dirname "$FABRIC_DIR")" && cd "$(dirname "$FABRIC_DIR")"
  curl -sSLO https://raw.githubusercontent.com/hyperledger/fabric/main/scripts/install-fabric.sh
  chmod +x install-fabric.sh
  ./install-fabric.sh --fabric-version 2.5.10 --ca-version 1.5.13 docker samples binary
fi
export PATH="$FABRIC_DIR/bin:$PATH" FABRIC_CFG_PATH="$FABRIC_DIR/config"
peer version | head -3

echo "==> 3/5 Réseau : 2 organisations + orderer + CA, canal $CHANNEL"
cd "$FABRIC_DIR/test-network"
./network.sh down || true
./network.sh up createChannel -c "$CHANNEL" -ca

echo "==> 4/5 Chaincode $CC_NAME, politique $CC_POLICY"
./network.sh deployCC -c "$CHANNEL" -ccn "$CC_NAME" -ccp "$CC_PATH" -ccl javascript -ccep "$CC_POLICY"

echo "==> 5/5 Configuration du backend"
ENV_FILE="$ROOT/backend/.env"
touch "$ENV_FILE"
for kv in "NEXUS_BLOCKCHAIN_MODE=fabric" "FABRIC_SAMPLES_DIR=$FABRIC_DIR" "FABRIC_CHANNEL=$CHANNEL" \
          "FABRIC_CHAINCODE=$CC_NAME" "FABRIC_POLICY=$CC_POLICY"; do
  k="${kv%%=*}"; sed -i "/^$k=/d" "$ENV_FILE"; echo "$kv" >> "$ENV_FILE"
done
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Image}}' | tee "$LOG_DIR/docker_ps.txt"

cat <<MSG

Fabric est prêt. Journal : $LOG_DIR
Étapes suivantes :
  bash deploy/fabric/fabric_proof.sh        # transaction + requêtes, résultats dans docs/proofs/fabric/
  sudo systemctl restart nexus-backend      # le backend passe en mode fabric (backend/.env)
Arrêt : cd $FABRIC_DIR/test-network && ./network.sh down
MSG
