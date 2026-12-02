# Intégration avec les étudiants A et B (Atelier 28)

Ce document décrit **ce que la partie C attend** du réseau Open5GS/UERANSIM et **ce qu'elle fournit**.
À partager avec les coéquipiers.

## 1. Réseau VirtualBox (exemple)

Adresses du laboratoire (rapport, partie 1) — réseau `192.168.163.0/24` :

| VM | Rôle | Adresse |
|---|---|---|
| VM1 | Open5GS (cœur 5G, natif puis Docker Compose) · UPF `10.45.0.1` | `192.168.163.129` |
| VM2 | UERANSIM v3.3.0 (nr-gnb + nr-ue) · UE `10.45.0.2` sur `uesimtun0` | `192.168.163.128` |
| 5G Nexus | FastAPI + React : Windows hôte ou 3e VM sur le même réseau | à renseigner dans `collector_config.json` |

La topologie affichée en mode « Réseau réel » est décrite dans `data/topology_lab_real.json`
(1 gNB ; ajouter une entrée par instance `nr-gnb`).

* Les machines doivent se pinguer sur le réseau VirtualBox.
* Sur la machine 5G Nexus : port **8000/TCP** ouvert (`sudo ufw allow 8000/tcp` si ufw actif).

## 2. Ce que le collecteur mesure (rien à coder côté A/B)

Copier le dossier `collector/` sur VM-A et VM-B (Python 3 standard, aucune dépendance).

| Mesure | Comment | Schéma |
|---|---|---|
| Latence, gigue, pertes | `ping -I uesimtunX` vers le DN | `latency_ms`, `jitter_ms`, `packet_loss_pct` |
| Débit | `iperf3 -u -B <ip uesimtunX>` (si `iperf_server` renseigné) | `throughput_mbps`, `demand_mbps` |
| CPU / mémoire du cœur | `psutil` ou `/proc` sur VM-A, processus `open5gs-*` | `cpu_pct`, `mem_pct` |
| Handover, enregistrement, PDU, échecs | suivi des logs UERANSIM (`ue.log`, `gnbX.log`) et Open5GS (`amf.log`, `smf.log`) | `handover_event`, événements blockchain |
| Slice | config du collecteur (IMSI → SST) | `slice_type`, `sst` |

Lancement :
```bash
# VM-B (UERANSIM) — rediriger les logs : nr-ue -c ue.yaml -n 3 > ~/ueransim-logs/ue.log 2>&1
python3 nexus_collector.py --config collector_config.json --mode ue
# VM-A (Open5GS)
python3 nexus_collector.py --config collector_config.json --mode core
# Test sans réseau (aucun envoi) :
python3 nexus_collector.py --config collector_config.json --mode ue --dry-run --once
```

Côté iperf3 : lancer `iperf3 -s` sur une machine joignable via le DN (ex. VM-A derrière l'UPF).

## 3. Grandeurs radio

UERANSIM ne simule pas de canal radio (pas de RSRP réaliste). Le Digital Twin calcule donc
RSRP/SINR/position pour chaque UE réel (association UE réel *i* ↔ UE jumeau *i*). **C'est une
limite assumée** : à écrire dans le rapport. Les handovers, eux, viennent bien des logs réels.

## 4. Tests contrôlés demandés à l'étudiant B (pour évaluer l'IA sur le réel)

1. **Fenêtre normale** de 10 min (trafic iperf3 nominal) → bouton « Recalibrer le seuil » (Settings).
2. **DoS contrôlé** (atelier 27, environnement isolé) en notant heure de début/fin → vérifier les alertes
   dans *Anomaly Center* et calculer précision/rappel.
3. **Handovers** : déplacer/rebasculer un UE entre gNB (selon la version UERANSIM) → *Handover Prediction* compare prédiction et événement observé.

## 5. API d'application des allocations (optionnelle, fournie par A/B)

Le bouton *Apply Recommendation* n'agit sur le réseau **que si** `NEXUS_APPLY_API_URL` est défini.
Contrat attendu (POST JSON, en-tête `Authorization: Bearer <token>`) :

```json
{
  "allocation_share": {"eMBB": 0.62, "URLLC": 0.30, "mMTC": 0.08},
  "capacity_mbps": 1200,
  "slices": [{"slice_type": "eMBB", "sst": 1, "sd": "000001", "share": 0.62}],
  "requested_by": "web-ui"
}
```
Réponse 2xx = appliqué. L'équipe B reste responsable de traduire ces parts en paramètres réels
(AMBR des sessions dans Open5GS/PCF, `tc` sur l'UPF, quotas Kubernetes…) **après validation humaine**.
Sans cette API, l'application est appliquée au Digital Twin uniquement et l'UI l'indique clairement.

## 6. Ce que la partie C fournit à l'intégration

* `http://192.168.56.10:8000` — interface complète (10 pages) + `/docs` (API Swagger)
* Export `real_network_metrics.csv` (Settings) → dataset Kaggle `real_5g` pour ré-entraîner
* Journal d'audit blockchain des alertes, handovers, décisions d'optimisation
