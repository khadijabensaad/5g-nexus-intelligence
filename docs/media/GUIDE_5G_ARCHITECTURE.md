# Guide — 5G Architecture Explorer

Page indépendante du jumeau numérique :

* **Architecture 5G** explique les composants internes et leurs échanges ;
* **Jumeau numérique** montre la topologie, les terminaux, les slices, la mobilité et les mesures.

Liens entre les deux : dans le jumeau, un UE → « Chemin dans l'architecture » ; un gNB → « Connexions N2 / N3 » ; le cœur → « Ouvrir l'architecture interne ».

## 1. Ce qui est représenté

| Couche | Éléments |
|---|---|
| Terminaux | jusqu'à 4 UE : identifiant, IMSI masqué, adresse IP, slice, état |
| RAN | gNB du laboratoire (VM2), gNB cible illustratif pour le handover |
| Cœur · plan de contrôle | AMF, SMF, AUSF, UDM, UDR, NRF, PCF, NSSF, bus SBI, MongoDB |
| Cœur · plan utilisateur | UPF (N3, N4, N6), pare-feu N6 |
| Réseau de données | Internet, serveur d'application, MEC / Edge |
| Plateforme | Docker, Kubernetes, Hyperledger Fabric, IA 5G Nexus, collecteur, Security Center |

## 2. Fidélité au laboratoire

| Statut | Signification | Source |
|---|---|---|
| Réel · vérifié | état confirmé | inventaire du collecteur (`systemctl is-active`, fichiers YAML), Docker, Fabric |
| Réel · non vérifié | présent dans la topologie déclarée du laboratoire | `data/topology_lab_real.json` |
| Indisponible | service arrêté ou en échec | collecteur |
| Simulé | issu du jumeau ou du laboratoire de sécurité | backend |
| Illustratif / non déployé | représenté pour comprendre, absent du laboratoire | — |

Aucune adresse ni aucun port n'est inventé. Les ports configurés s'affichent seulement après l'inventaire du collecteur ; les ports des protocoles (NGAP 38412, GTP-U 2152, PFCP 8805) sont indiqués comme « port standard ».

Pour passer les NF en « Réel · vérifié » (VM1) :

```bash
python3 nexus_collector.py --config collector_config.json --mode core
```

Le collecteur lit `/etc/open5gs/<nf>.yaml` (sections sbi, ngap, gtpu, pfcp, session) et l'état systemd de chaque `open5gs-<nf>d`, toutes les 30 s. Sur VM2 (`--mode ue`), il lit la configuration du gNB (`gnb_configs`) et l'adresse de chaque `uesimtunX`.

## 3. Interactions

* 3D : tourner (clic gauche), zoomer (molette), déplacer (clic droit). 2D : schéma 3GPP à plat, repli automatique sans WebGL.
* Clic sur un composant : nom, rôle (mode Débutant) ou détails techniques (mode Technique), machine, adresse, ports, interfaces, protocoles, connexions, journaux récents.
* Filtres : plan de contrôle, plan utilisateur, RAN, cœur 5G, slicing, Edge, blockchain, sécurité.
* Couches : masquer ou afficher chaque couche.

## 4. Procédures animées

| Procédure | Étapes |
|---|---|
| Enregistrement | UE → gNB → AMF → AUSF → UDM → … → Registration Accept |
| Authentification 5G-AKA | SUCI, vecteur AV, RAND/AUTN, RES*, Security Mode |
| Session PDU | AMF → SMF → PCF → UPF (PFCP) → gNB → adresse IP |
| SMF ↔ UPF | association PFCP, règles PDR/FAR/QER, rapport d'usage |
| Données utilisateur | UE → gNB → UPF (GTP-U N3) → pare-feu → Internet et retour |
| Handover | Measurement Report → Xn → RRC Reconfiguration → Path Switch → nouveau tunnel N3 |
| Sélection de slice | NSSAI → NSSF → S-NSSAI de la session |
| Événement de sécurité | flot suspect → pare-feu → Security Center → empreinte dans Fabric |

Lecture, pause, étape par étape ; chaque étape affiche l'émetteur, le destinataire, le message et le protocole.

## 5. Vérification

* Vue 2D : testée (Playwright, 1440 × 900 et 390 × 844), captures `docs/screenshots/40_*` à `45_*`.
* Vue 3D (React Three Fiber) : **non testée dans l'environnement de développement** (three.js non installable). La tester dans le navigateur : `npm run dev`, page Architecture 5G, bouton 3D. En cas d'erreur WebGL, la page bascule seule en 2D.

## 6. Fichiers

`backend/app/services/architecture.py`, `frontend/src/pages/Architecture.jsx`, `frontend/src/arch/` (`ArchScene.jsx`, `ArchMap2D.jsx`, `model.js`), `collector/nexus_collector.py` (inventaire).
