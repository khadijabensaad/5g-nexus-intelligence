# Dictionnaire de données — schéma commun 5G Nexus (v1.0.0)

Toutes les sources (`synthetic_demo`, `kaggle_public`, `generated_ai`, `real_5g`) sont converties vers ce schéma avant d'entrer dans les modèles.

| Colonne | Type | Unité | Bornes | Description | Origine dans le réseau réel |
|---|---|---|---|---|---|
| `timestamp` | datetime | ISO-8601 |  | Horodatage de la mesure (UTC) | horloge du collecteur |
| `source` | str | - |  | Provenance : synthetic_demo / kaggle_public / generated_ai / real_5g | fixé à real_5g par le collecteur |
| `scenario_id` | str | - |  | Identifiant d'épisode/scénario *(optionnel)* | nom du test lancé par l'équipe B |
| `ue_id` | str | - |  | Identifiant UE (ex: ue-001) | IMSI UERANSIM |
| `imsi` | str | - |  | IMSI *(optionnel)* | config UE UERANSIM (supi) |
| `gnb_id` | str | - |  | gNodeB serveur | logs UERANSIM / AMF (NGAP) |
| `slice_type` | str | - |  | eMBB / URLLC / mMTC | S-NSSAI (sst) de la session PDU |
| `sst` | int | - | [1, 3] | Slice/Service Type | config UE / SMF |
| `x_m` | float | m | [-2000, 2000] | Position X de l'UE *(optionnel)* | scénario de mobilité (UERANSIM ne simule pas la position) |
| `y_m` | float | m | [-2000, 2000] | Position Y de l'UE *(optionnel)* | scénario de mobilité |
| `speed_mps` | float | m/s | [0, 60] | Vitesse de l'UE *(optionnel)* | scénario de mobilité |
| `rsrp_dbm` | float | dBm | [-140, -40] | RSRP cellule serveuse *(optionnel)* | calculé par le Digital Twin (UERANSIM n'a pas de canal radio réel) |
| `sinr_db` | float | dB | [-10, 40] | SINR *(optionnel)* | Digital Twin |
| `neighbor_gnb_id` | str | - |  | Meilleure cellule voisine *(optionnel)* | Digital Twin |
| `neighbor_rsrp_dbm` | float | dBm | [-140, -40] | RSRP meilleure voisine *(optionnel)* | Digital Twin |
| `latency_ms` | float | ms | [0, 5000] | Latence aller-retour | ping -I uesimtun0 vers le DN |
| `jitter_ms` | float | ms | [0, 2000] | Gigue | iperf3 -u (jitter) ou écart-type ping |
| `throughput_mbps` | float | Mbps | [0, 10000] | Débit mesuré | iperf3 via uesimtun0 |
| `demand_mbps` | float | Mbps | [0, 10000] | Débit demandé par l'application *(optionnel)* | débit cible iperf3 (-b) |
| `packet_loss_pct` | float | % | [0, 100] | Pertes paquets | ping / iperf3 -u |
| `cpu_pct` | float | % | [0, 100] | CPU du cœur (UPF/AMF) | psutil / docker stats sur la VM Open5GS |
| `mem_pct` | float | % | [0, 100] | Mémoire du cœur | psutil / docker stats |
| `cell_load` | float | ratio | [0, 3] | Charge de la cellule serveuse (0-1+) *(optionnel)* | somme des débits UE du gNB / capacité configurée |
| `handover_event` | int | 0/1 | [0, 1] | Un handover a eu lieu à cet instant | logs UERANSIM gNB/UE (handover, release, re-registration) |
| `handover_success` | int | 0/1 | [0, 1] | Succès du handover (si event=1) *(optionnel)* | logs AMF (Handover Notify / échec) |
| `target_gnb_id` | str | - |  | gNB cible du handover *(optionnel)* | logs UERANSIM |
| `is_anomaly` | int | 0/1 | [0, 1] | Label d'anomalie (connu seulement en synthétique/tests contrôlés) *(optionnel)* | tests contrôlés de l'équipe B (ex: DoS atelier 27) |
| `anomaly_type` | str | - |  | Type d'anomalie injectée *(optionnel)* | journal des tests contrôlés |

## Profils de slices

| Slice | SST | SD | 5QI | Latence cible | Débit cible | Priorité |
|---|---|---|---|---|---|---|
| eMBB | 1 | 000001 | 9 | 20.0 ms | 50.0 Mbps | 2 |
| URLLC | 2 | 000002 | 82 | 5.0 ms | 5.0 Mbps | 3 |
| mMTC | 3 | 000003 | 79 | 100.0 ms | 0.2 Mbps | 1 |

## Fichiers du dataset synthétique (data/synthetic/)

| Fichier | Contenu | Ateliers |
|---|---|---|
| synthetic_network_metrics.csv | 108 000 lignes : 3 scénarios × 30 UE × 1 200 s, toutes colonnes | 14, 20, 23 |
| synthetic_mobility.csv | sous-ensemble mobilité / radio / handover | 24 |
| synthetic_anomalies.csv | sous-ensemble QoS + labels `is_anomaly`, `anomaly_type` | 25 |
| synthetic_slice_load.csv | demande/débit agrégés par slice, fenêtres de 5 s (DDoS exclu) | 22, 26 |
| network_topology.json | 3 gNB + cœur Open5GS + slices | 20 |
| network_metrics_schema.json | ce schéma en JSON | tous |
| generation_manifest.json | graine, scénarios, plans d'anomalies, taux | traçabilité |