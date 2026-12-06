#!/usr/bin/env bash
# Atelier 27 — DoS CONTRÔLÉ dans le laboratoire isolé (VM2 UERANSIM, avec l'étudiant B).
# Envoie un flot UDP iperf3 limité en débit et en durée depuis l'interface UE vers la passerelle du laboratoire.
#   - cible : uniquement une adresse du laboratoire (refus si hors 10.45.0.0/16 ou 192.168.163.0/24)
#   - durée : 60 s maximum ; débit : 200 Mbit/s maximum
# Prérequis : iperf3 -s sur la VM Open5GS (cible) ; collecteur actif pour mesurer avant/après.
# Usage : bash dos_controlled.sh <ip_cible_du_labo> [durée_s=30] [débit=150M] [interface=uesimtun0]
set -euo pipefail
TARGET="${1:?ip cible du laboratoire}"; DUR="${2:-30}"; RATE="${3:-150M}"; IFACE="${4:-uesimtun0}"
case "$TARGET" in 10.45.*|192.168.163.*) ;; *) echo "Refusé : la cible doit appartenir au laboratoire isolé."; exit 1;; esac
[ "$DUR" -le 60 ] || { echo "Durée limitée à 60 s"; exit 1; }
num="${RATE%M}"; [ "${num:-0}" -le 200 ] || { echo "Débit limité à 200M"; exit 1; }
SRC=$(ip -4 -o addr show "$IFACE" | awk '{print $4}' | cut -d/ -f1)
[ -n "$SRC" ] || { echo "Interface $IFACE sans adresse : UE non connecté ?"; exit 1; }
echo "[$(date -Iseconds)] DÉBUT DoS contrôlé $SRC -> $TARGET, $RATE pendant $DUR s" | tee -a dos_controlled.log
iperf3 -u -c "$TARGET" -B "$SRC" -b "$RATE" -l 200 -t "$DUR" | tee -a dos_controlled.log
echo "[$(date -Iseconds)] FIN DoS contrôlé" | tee -a dos_controlled.log
echo "Notez ces deux heures : Security Center → Laboratoire réel → fenêtres Avant / Après."
