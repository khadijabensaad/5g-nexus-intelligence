# Tableau de conformité — 28 ateliers (5G Nexus v3, 06/12/2026)

Statuts : **Réalisé** (exécuté et prouvé) · **Partiel** · **Manquant** · **Non vérifié** (code prêt, exécution à prouver sur le laboratoire).
Les ateliers 1 à 13 et 15 à 19 relèvent des étudiants A et B : la plateforme les exploite (mesures, événements) sans les remplacer.

| # | Objectif (cahier des charges) | Réalisé dans 5G Nexus | Restant | Fichiers | Tester | Résultat obtenu | Preuve | Statut |
|---|---|---|---|---|---|---|---|---|
| 1 | Installer Open5GS, UERANSIM, Wireshark sur VM | Topologie du laboratoire déclarée (VM1 192.168.163.129, VM2 192.168.163.128) | Installation (équipe) | `data/topology_lab_real.json` | — | — | rapport partie 1 | Non vérifié (équipe) |
| 2 | Observer enregistrement et authentification | Procédures animées (Architecture), événements `registration_success`, rejets d'authentification lus dans les logs | Capture Wireshark (équipe) | `services/architecture.py`, `collector/` | collecteur `--mode ue` | — | — | Partiel |
| 3 | Sessions PDU et connectivité | Procédure animée ; latence/pertes via `ping -I uesimtun0` | Mesures réelles longues | `collector/nexus_collector.py` | collecteur | 3 lignes de test (UE déconnecté) | `collector/real_network_metrics.csv` | Non vérifié |
| 4 | Plusieurs UE | Collecteur multi-UE ; 24 UE dans le jumeau | Essai réel multi-UE | `collector/` | `ues` dans la configuration | — | — | Partiel |
| 5 | Performance et QoS | Latence, gigue, débit, pertes par slice (Données) | Campagne réelle | `pages/DataExplorer.jsx` | page Données | jeu synthétique | captures `05_data` | Partiel |
| 6 | Network Slicing | Slices eMBB/URLLC/mMTC (SST), ACL de flux par slice | Isolation prouvée dans Open5GS (équipe) | `nexus_core/schema.py`, `security_lab.py` | Architecture → filtre Slicing | — | — | Partiel |
| 7 | NFV sur plusieurs VM | Plan de déploiement (page Déploiement) | Équipe | `services/infra.py` | page Déploiement | — | — | Non vérifié (équipe) |
| 8 | Performance de l'infrastructure virtualisée | CPU/mémoire du cœur (collecteur `--mode core`) | Mesures comparatives | `collector/` | collecteur | — | — | Partiel |
| 9 | Conteneurisation des NF | Application et Fabric conteneurisés ; inventaire Docker | NF 5G en conteneurs (étude, équipe) | `docker-compose.yml`, `services/infra.py` | `docker compose up` | — | — | Partiel |
| 10 | Comparaison VM / conteneurs | Plan argumenté (où, comment, pourquoi) | Mesures comparatives | `GUIDE_DOCKER_CLOUD_EDGE.md` | — | — | — | Manquant (mesures) |
| 11 | Orchestration | — | Kubernetes (étudiant A) | — | — | — | — | Manquant |
| 12 | MEC / Edge | Service Edge, mesure RTT Edge/central, modèle comparatif étiqueté | Déployer le service Edge et mesurer | `deploy/edge/`, `services/infra.py` | page Déploiement | modèle : −65 % à 200 req/s (simulé) | capture `60_infra` | Non vérifié (mesure réelle) |
| 13 | O-RAN CU/DU | Présenté comme non déployé | Hors périmètre | — | — | — | — | Manquant |
| 14 | Datasets 5G | Schéma commun 28 colonnes, jeu synthétique, qualité, export, notebook A14 | Plus de données réelles | `nexus_core/schema.py`, `data/` | page Données, notebook | 108 000 lignes × 28 colonnes (synthétique) | captures, notebook | Réalisé (synthétique) |
| 15 | Mobilité et handover | Handovers du jumeau, procédure animée, handovers réels lus dans les logs | Handover réel entre 2 gNB (équipe) | `simulator.py`, `architecture.py` | Jumeau, Architecture → Handover | — | captures | Partiel |
| 16–19 | QoS eMBB / URLLC / mMTC | Profils de slice, objectifs de latence, optimisation par slice | Essais réels par slice | `schema.py`, `optimizer.py` | page Optimisation | — | captures | Partiel |
| 20 | Digital Twin | Jumeau temps réel, scénarios, 2D testée, lien vers l'architecture | Test 3D dans un navigateur | `services/hub.py`, `twin/` | page Jumeau | 2D OK (Playwright) | captures `02`–`04` | Partiel (3D non vérifiée) |
| 21 | Blockchain privée Fabric | Registre local SHA-256 + Merkle ; Fabric 2 orgs, canal, chaincode, politique, file d'ancrage, 4 états, pipeline de preuve, audit | Exécuter Fabric sur la VM et joindre les preuves | `services/ledger.py`, `services/fabric.py`, `deploy/fabric/`, `blockchain/` | `bash deploy/fabric/setup_fabric.sh && bash deploy/fabric/fabric_proof.sh` | local : falsification détectée ; chaincode : 6 contrôles OK (bouchon) | captures `30`–`35`, `docs/proofs/fabric/` (après exécution) | Non vérifié (Fabric) · Réalisé (local) |
| 22 | Quantique | QUBO, QAOA simulé, 4 solveurs comparés | — | `nexus_core/quantum.py` | page Quantique | QAOA atteint l'optimum | test `test_quantum_matches_optimum` | Réalisé (simulation) |
| 23 | IA générative | Copule gaussienne, validation KS, configurations de slice | — | `nexus_core/generative.py` | page IA générative | validé | test `test_generative_validation` | Réalisé |
| 24 | Prédiction de handover | Régression logistique, F1 0,587, AUC 0,959 | Évaluation sur handovers réels | `training.py`, artefacts | page Handover | métriques test | `handover_pipeline.metadata.json` | Réalisé (synthétique) |
| 25 | Détection d'anomalies | Isolation Forest + Random Forest, 7 catégories, lissage | Évaluation sur attaques réelles | `hub.py`, `security_lab.py` | page Anomalies | rappel 0,79, AUC 0,96 | artefacts | Réalisé (synthétique) |
| 26 | Optimisation dynamique | Prévision de demande + programmation linéaire, avant/après | Application réelle (API de l'équipe) | `optimizer.py` | page Optimisation | MAE 15 Mbit/s | artefacts | Réalisé (jumeau) |
| 27 | Cybersécurité | Laboratoire isolé (DoS, usurpation, UE non autorisé), firewall, ACL, anti-usurpation, versions, IA 7 catégories, avant/après, export nftables, liaison blockchain | DoS contrôlé et UE non autorisé sur les VM avec l'étudiant B | `security_lab.py`, `services/security.py`, `deploy/security/` | Security Center → Laboratoire | DoS : latence 133 → 23 ms, pertes 59,9 → 0,05 % (simulé) | tests v3, captures `20`–`27` | Réalisé (simulé) · Non vérifié (réel) |
| 28 | Projet intégrateur | Integration Lab 15 étapes (source de chaque étape affichée), Architecture 5G, collecteur, inventaire réel | Déroulé en mode réel avec l'équipe | `services/integration.py`, `pages/IntegrationLab.jsx` | Integration Lab → Lancer | 15/15 étapes, verdict INTÈGRE (démonstration) | test `test_architecture_fidelity_and_integration`, captures `50`–`53` | Partiel |
