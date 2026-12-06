# Audit complet — 5G Nexus v2 face au cahier des charges

Audit réalisé le 06/12/2026 sur `5G-NEXUS-v2` (fusionné dans v1), avant les travaux v3.
Référence : *Projet fédérateur 1 — 03/10/2026* (28 ateliers).

Statuts : **Réalisé** (code + preuve exécutée) · **Partiel** · **Manquant** · **Non vérifié** (code présent, exécution non prouvée) · **Équipe** (périmètre étudiant A ou B, la plateforme ne fait que l'exploiter).

## 1. Ce qui a été réellement exécuté pendant l'audit

| Vérification | Commande | Résultat |
|---|---|---|
| Tests unitaires backend | `cd backend && python tests/test_core.py` | 9 / 9 OK (Linux, 06/12/2026) |
| Interface (harnais Playwright, vue 2D) | `node /tmp/harness/e2e.mjs` (v2) | 10 pages chargées, 0 erreur console |
| Scène 3D React Three Fiber | — | **Jamais exécutée** (three.js non installable dans l'environnement de build) |
| `npm run build` | — | **Non exécuté** dans l'environnement de build ; exécuté par l'utilisatrice sous Windows (`npm run dev`) |
| Hyperledger Fabric | — | **Jamais exécuté** : aucun réseau Fabric n'a tourné, aucune transaction prouvée |
| Collecteur sur Open5GS / UERANSIM | `real_network_metrics.csv` | 3 lignes seulement, UE déconnecté : chaîne réelle **non prouvée** de bout en bout |

## 2. Ateliers de l'étudiante C (cœur du projet)

| Atelier | Statut v2 | Preuves techniques | Écart principal |
|---|---|---|---|
| 14 — Datasets 5G | Réalisé | `nexus_core/schema.py`, `generator.py`, `data/synthetic/`, notebook A14, page Données | Données réelles encore trop peu nombreuses |
| 20 — Digital Twin | Partiel | `hub.py`, `simulator.py`, page Jumeau (2D testée) | 3D non testée ; pas de lien avec l'architecture interne du cœur |
| 21 — Blockchain / Fabric | Partiel | `services/ledger.py` (SHA-256, Merkle, chaînage), chaincode `nexus-events`, `setup_fabric.sh`, page Blockchain, falsification testée | Fabric jamais déployé ; ancrage **synchrone** (bloquerait la boucle temps réel) ; pas d'état « en attente » / « indisponible » ; organisations, peers, orderer invisibles |
| 22 — Quantique | Réalisé | `quantum.py` (QUBO, QAOA simulé), test `test_quantum_matches_optimum` | Simulation sur CPU (aucun matériel quantique) — à dire |
| 23 — IA générative | Réalisé | `generative.py` (copule gaussienne, KS), test `test_generative_validation` | — |
| 24 — Handover | Réalisé (synthétique) | `handover_pipeline` F1 0,587 / AUC 0,959 | Non évalué sur handovers réels |
| 25 — Anomalies | Réalisé (synthétique) | IsolationForest + RandomForest, lissage 2/3 | Non évalué sur attaques réelles |
| 26 — Optimisation | Réalisé (jumeau) | `optimizer.py` (HiGHS), simulation avant/après | Application réelle seulement via API de l'équipe |
| 28 — Intégration | Partiel | Collecteur, mode réel, topologie du laboratoire | Pas de démonstration bout en bout UE → IA → sécurité → blockchain |

## 3. Atelier 27 — Cybersécurité

| Étape du cahier des charges | Statut v2 | Constat |
|---|---|---|
| Environnement de test isolé | Manquant | Non documenté |
| Simuler une attaque DoS | Partiel | `ddos_flood` = anomalie de métriques, pas une attaque avec flux, cible et conséquences |
| Scénario de spoofing | Manquant | — |
| Intrusion d'UE | Manquant | — |
| Observer les logs | Partiel | Le collecteur lit les logs mais ne repère pas les rejets d'authentification |
| Firewall | Manquant | — |
| ACL | Manquant | — |
| Monitoring / alertes | Partiel | Alertes IA présentes, aucun tableau de bord sécurité |
| Avant / après mitigation | Manquant | — |

Détection ≠ protection : l'IA signale un comportement atypique, elle ne bloque rien.

## 4. Autres ateliers (périmètre équipe)

| Atelier | Statut | Ce que la plateforme apporte |
|---|---|---|
| 1 — Installation 5G | Équipe | Topologie réelle (`topology_lab_real.json`) |
| 2 — Attachement / authentification | Équipe | Événements `registration_success` lus dans les logs |
| 3 — Session PDU | Équipe | Événements `pdu_session_established` |
| 4 — Plusieurs UE | Équipe | Collecteur multi-UE |
| 5 — Performance et QoS | Équipe | Latence, gigue, débit, pertes mesurés |
| 6 — Network Slicing | Équipe / Partiel | Slice déduite du SST ; isolation dans Open5GS non prouvée |
| 7–8 — Virtualisation | Équipe | — |
| 9–11 — Conteneurs / orchestration | Manquant | `docker-compose.yml` ne lance que l'application NEXUS |
| 12 — MEC / Edge | Manquant | — |
| 13 — O-RAN | Manquant | — |
| 15 — Mobilité / handover | Équipe / Partiel | Handovers des logs UERANSIM si présents |
| 16–19 — QoS avancée | Équipe / Partiel | Profils de slices dans le schéma |

## 5. Risques relevés dans le code

1. `FabricLedger._anchor` appelle `peer chaincode invoke --waitForEvent` pour chaque événement **dans** la boucle temps réel : avec Fabric actif, chaque seconde de tick prendrait plusieurs secondes.
2. Le canal Fabric s'appelle `mychannel` (nom générique du test-network) ; aucune politique d'endossement explicite.
3. Aucune distinction visuelle entre composants réels, simulés et non déployés hors du jumeau.
4. Le registre local est présenté sur la même page que Fabric sans comparaison claire.

Suite : `MISSING_FEATURES.md` (liste détaillée) et `ROADMAP_IMPLEMENTATION.md` (ordre de travail).

## 6. Après les travaux v3

* Défaut découvert pendant les tests : `np.random.integers` faisait échouer le tick du jumeau à chaque anomalie automatique (corrigé).
* État final, atelier par atelier : `CONFORMITE_28_ATELIERS.md`.
* Ce qui a été exécuté et ce qui reste à prouver sur le laboratoire : `TEST_RESULTS.md`.
