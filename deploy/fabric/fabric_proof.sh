#!/usr/bin/env bash
# Atelier 21 — Preuve de fonctionnement du réseau Fabric : chaque commande et sa sortie sont
# enregistrées dans docs/proofs/fabric/proof-<date>/ (à joindre au rapport).
#   1. état des conteneurs     2. définition du chaincode validée par Org1 et Org2
#   3. hauteur du canal        4. transaction RecordEvent (endossée par les 2 organisations)
#   5. requête depuis Org1     6. requête depuis Org2     7. historique de la clé     8. nouvelle hauteur
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
FABRIC_DIR="${FABRIC_SAMPLES_DIR:-$HOME/fabric-samples}"
CHANNEL="${FABRIC_CHANNEL:-nexuschannel}"
CC="${FABRIC_CHAINCODE:-nexusevents}"
OUT="$ROOT/docs/proofs/fabric/proof-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$OUT"
TN="$FABRIC_DIR/test-network"; ORG="$TN/organizations"
export PATH="$FABRIC_DIR/bin:$PATH" FABRIC_CFG_PATH="$FABRIC_DIR/config" CORE_PEER_TLS_ENABLED=true
ORDERER_CA="$ORG/ordererOrganizations/example.com/tlsca/tlsca.example.com-cert.pem"
ORG1_CA="$ORG/peerOrganizations/org1.example.com/tlsca/tlsca.org1.example.com-cert.pem"
ORG2_CA="$ORG/peerOrganizations/org2.example.com/tlsca/tlsca.org2.example.com-cert.pem"
as_org() {
  if [ "$1" = 1 ]; then export CORE_PEER_LOCALMSPID=Org1MSP CORE_PEER_TLS_ROOTCERT_FILE=$ORG1_CA \
      CORE_PEER_MSPCONFIGPATH=$ORG/peerOrganizations/org1.example.com/users/Admin@org1.example.com/msp CORE_PEER_ADDRESS=localhost:7051
  else export CORE_PEER_LOCALMSPID=Org2MSP CORE_PEER_TLS_ROOTCERT_FILE=$ORG2_CA \
      CORE_PEER_MSPCONFIGPATH=$ORG/peerOrganizations/org2.example.com/users/Admin@org2.example.com/msp CORE_PEER_ADDRESS=localhost:9051
  fi
}
step() { local n="$1"; shift; echo "### $n" | tee -a "$OUT/summary.txt"; echo "\$ $*" > "$OUT/$n.txt"; "$@" >> "$OUT/$n.txt" 2>&1; local rc=$?; echo "rc=$rc" | tee -a "$OUT/summary.txt"; return $rc; }

EID="proof-$(date +%s)"
BODY="{\"event_id\":\"$EID\",\"event_type\":\"fabric_proof\"}"
HASH=$(printf '%s' "$BODY" | sha256sum | cut -d' ' -f1)
echo "$BODY" > "$OUT/offchain_payload.json"; echo "$HASH" > "$OUT/sha256.txt"

as_org 1
step 01_docker_ps docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Image}}'
step 02_querycommitted peer lifecycle chaincode querycommitted -C "$CHANNEL" -n "$CC"
step 03_height_before peer channel getinfo -c "$CHANNEL"
step 04_invoke peer chaincode invoke -o localhost:7050 --ordererTLSHostnameOverride orderer.example.com --tls --cafile "$ORDERER_CA" \
  -C "$CHANNEL" -n "$CC" --peerAddresses localhost:7051 --tlsRootCertFiles "$ORG1_CA" --peerAddresses localhost:9051 --tlsRootCertFiles "$ORG2_CA" \
  --waitForEvent -c "{\"function\":\"RecordEvent\",\"Args\":[\"$EID\",\"fabric_proof\",\"$(date -Iseconds)\",\"fabric_proof.sh\",\"$HASH\"]}"
step 05_query_org1 peer chaincode query -C "$CHANNEL" -n "$CC" -c "{\"function\":\"GetEvent\",\"Args\":[\"$EID\"]}"
as_org 2
step 06_query_org2 peer chaincode query -C "$CHANNEL" -n "$CC" -c "{\"function\":\"GetEvent\",\"Args\":[\"$EID\"]}"
step 07_history peer chaincode query -C "$CHANNEL" -n "$CC" -c "{\"function\":\"GetHistory\",\"Args\":[\"$EID\"]}"
as_org 1
step 08_height_after peer channel getinfo -c "$CHANNEL"
echo "### 09_immutabilite (doit échouer : clé déjà écrite)" | tee -a "$OUT/summary.txt"
peer chaincode invoke -o localhost:7050 --ordererTLSHostnameOverride orderer.example.com --tls --cafile "$ORDERER_CA" \
  -C "$CHANNEL" -n "$CC" --peerAddresses localhost:7051 --tlsRootCertFiles "$ORG1_CA" --peerAddresses localhost:9051 --tlsRootCertFiles "$ORG2_CA" \
  -c "{\"function\":\"RecordEvent\",\"Args\":[\"$EID\",\"fabric_proof\",\"x\",\"x\",\"$HASH\"]}" > "$OUT/09_immutabilite.txt" 2>&1 \
  && echo "INATTENDU : réécriture acceptée" | tee -a "$OUT/summary.txt" || echo "OK : réécriture refusée" | tee -a "$OUT/summary.txt"

if grep -q "$HASH" "$OUT/05_query_org1.txt" && grep -q "$HASH" "$OUT/06_query_org2.txt"; then
  echo "RÉSULTAT : transaction enregistrée et lue par Org1 et Org2 (hash $HASH)" | tee -a "$OUT/summary.txt"
else
  echo "RÉSULTAT : ÉCHEC — voir les fichiers de $OUT" | tee -a "$OUT/summary.txt"; exit 1
fi
echo "Preuves : $OUT"
