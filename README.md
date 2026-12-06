# 5G Nexus Intelligence

**Plateforme de supervision intelligente d'un réseau 5G de laboratoire** : jumeau numérique, intelligence artificielle, cybersécurité et blockchain, dans une seule application web.

Projet fédérateur 5G · ISI Tunis · Partie C (données, IA, technologies émergentes) · Khadija Bensaad

![Vue d'ensemble de 5G Nexus](docs/screenshots/readme/01_vue_ensemble.png)

---

## Sommaire

1. [En bref](#1-en-bref)
2. [Architecture : comment tout s'enchaîne](#2-architecture--comment-tout-senchaîne)
3. [Visite guidée de l'interface](#3-visite-guidée-de-linterface)
4. [L'intelligence artificielle en détail](#4-lintelligence-artificielle-en-détail)
5. [Démarrer sur Windows](#5-démarrer-sur-windows)
6. [Entraîner les modèles sur Kaggle](#6-entraîner-les-modèles-sur-kaggle)
7. [Passer aux mesures réelles](#7-passer-aux-mesures-réelles)
8. [Déployer sur la VM Ubuntu](#8-déployer-sur-la-vm-ubuntu)
9. [Blockchain, sécurité, Edge](#9-blockchain-sécurité-edge)
10. [Tests](#10-tests)
11. [Réel, simulé ou illustratif ? Garde-fous](#11-réel-simulé-ou-illustratif--garde-fous)
12. [Limites](#12-limites)
13. [Documentation](#13-documentation)

---

## 1. En bref

| Je veux… | Page | Ateliers |
|---|---|---|
| **Observer** antennes, terminaux, slices et mesures en temps réel, en 2D ou en 3D | Vue d'ensemble, Jumeau numérique, Architecture 5G, Données | 14, 20, 28 |
| **Prévoir** les changements d'antenne, repérer les anomalies, anticiper la demande | Handover, Anomalies, Optimisation | 24, 25, 26 |
| **Générer** des données et des configurations réalistes | IA générative | 23 |
| **Comparer** une optimisation classique et quantique | Quantique | 22 |
| **Protéger** : attaques contrôlées, firewall, ACL, avant / après | Security Center | 27 |
| **Prouver** qu'un événement n'a pas été modifié | Blockchain | 21 |
| **Dérouler** tout le scénario, du terminal à la preuve | Integration Lab | 28 |
| **Savoir** où tourne chaque composant (Docker, Edge) | Déploiement | 9 à 12 |

**Principe clé : un seul schéma de données.** La plateforme fonctionne d'abord avec des **mesures simulées** (`synthetic_demo`, produites par le jumeau numérique), puis avec les **mesures réelles** Open5GS / UERANSIM (`real_5g`, envoyées par le collecteur), **sans modifier les modèles**. La source active est toujours affichée en haut à droite de l'interface.

---

## 2. Architecture : comment tout s'enchaîne

```mermaid
flowchart LR
    subgraph LAB["Laboratoire 5G · VirtualBox"]
        UE["UE<br/>UERANSIM"] --> GNB["gNB<br/>VM2 · 192.168.163.128"] --> CORE["Cœur 5G Open5GS<br/>VM1 · 192.168.163.129"]
    end
    UE -. ping, iperf3 .-> COL["Collecteur<br/>mesures, journaux, état des NF"]
    CORE -. CPU, logs, systemd .-> COL
    TWIN["Jumeau numérique<br/>mode démonstration"] -. mesures simulées .-> API
    COL -- mesures réelles --> API["Backend FastAPI<br/>+ SQLite"]
    KAGGLE["Notebooks Kaggle"] -- "modèles .joblib" --> IA
    API --> IA["IA<br/>handover · anomalies · demande"]
    API --> SEC["Security Center<br/>firewall · ACL"]
    API --> BC["Blockchain<br/>SHA-256 · Hyperledger Fabric"]
    API -- "REST + WebSocket" --> UI["Interface React<br/>14 pages"]
```

### Le trajet d'une mesure

1. **Production** : en démonstration, le jumeau numérique simule chaque seconde 3 antennes et 24 terminaux (mobilité, radio, trafic, anomalies). En mode réel, le collecteur mesure chaque terminal du laboratoire (`ping` et `iperf3` sur `uesimtunX`) et lit les journaux d'Open5GS et d'UERANSIM.
2. **Mise au format** : toute mesure est convertie dans le même schéma de 28 colonnes (`nexus_core/schema.py`) puis stockée dans SQLite.
3. **Analyse** : à chaque seconde, les modèles prédisent les handovers, notent les anomalies et prévoient la demande par slice.
4. **Traçabilité** : les événements importants (alertes, décisions, changements de règles, événements réels) sont scellés dans la blockchain.
5. **Affichage** : l'interface reçoit l'état complet par WebSocket (repli automatique en requêtes HTTP).

### Deux modes, même application

| Mode | D'où viennent les mesures | Quand l'utiliser |
|---|---|---|
| **Démonstration** (`synthetic_demo`) | le jumeau numérique | développement, présentation sans le laboratoire |
| **Réseau réel** (`real_5g`) | le collecteur installé sur VM1 et VM2 | tests sur le réseau de l'équipe |

### Technologies

| Couche | Choix | Pourquoi |
|---|---|---|
| Interface | React 18, Vite, React Three Fiber (3D), Framer Motion, graphiques SVG faits maison | aucune ressource externe : fonctionne hors ligne sur la VM |
| Backend | FastAPI, SQLite, WebSocket | une seule machine, aucun serveur de base de données à installer |
| IA | numpy, pandas, scipy, scikit-learn | même code sur Kaggle (entraînement) et dans le backend (prédiction) |
| Blockchain | chaîne SHA-256 + arbre de Merkle locale, Hyperledger Fabric 2.5 | principe démontrable partout, registre partagé sur la VM |
| Collecteur | Python, bibliothèque standard uniquement | à copier sur les VM sans rien installer |

### Organisation du code

```
5G-NEXUS/
├── backend/
│   ├── nexus_core/           logique partagée Kaggle + backend
│   │   ├── schema.py           A14  schéma commun (28 colonnes), qualité, nettoyage
│   │   ├── simulator.py        A20  jumeau : mobilité, radio 3GPP 38.901, handover A3, QoS, anomalies
│   │   ├── generator.py        A14  génération des jeux synthetic_demo
│   │   ├── features.py         A24-26 variables d'entrée, identiques à l'entraînement et en production
│   │   ├── training.py         A24-26 comparaison de modèles, export des pipelines
│   │   ├── evaluation.py       test sur mesures réelles : dérive KS, recalibrage du seuil
│   │   ├── quantum.py          A22  QUBO + exhaustif, glouton, recuit, QAOA simulé
│   │   ├── generative.py       A23  copule gaussienne, validation, configurations de slices
│   │   ├── optimizer.py        A26  programmation linéaire, avant / après
│   │   └── security_lab.py     A27  firewall, ACL, scénarios d'attaque simulés
│   ├── app/
│   │   ├── services/hub.py     cœur temps réel : jumeau, ingestion réelle, IA, alertes
│   │   ├── services/ledger.py  A21  registre local ; fabric.py : passerelle Hyperledger Fabric
│   │   ├── services/security.py A27 Security Center ; architecture.py, integration.py (A28) ; infra.py
│   │   └── api/                routes REST et WebSocket
│   ├── artifacts/            modèles entraînés (.joblib + .metadata.json)
│   └── tests/                test_core.py, test_v3.py
├── frontend/src/             pages React, jumeau 3D/2D, architecture, sécurité, blockchain
├── kaggle/notebooks/         5G_Nexus_All_Workshops.ipynb (tout-en-un) + 7 notebooks par atelier
├── data/                     jeu synthetic_demo (108 000 lignes), topologie du laboratoire
├── collector/                collecteur de mesures réelles
├── blockchain/chaincode/     chaincode Fabric « nexusevents » (JavaScript)
├── deploy/                   Ubuntu (systemd), Docker, Fabric, sécurité, Edge
├── docs/                     guides, audit, conformité, captures
└── tools/                    génération des notebooks, scripts Windows
```

---

## 3. Visite guidée de l'interface

### Superviser

#### Jumeau numérique · atelier 20

Une copie virtuelle du réseau, mise à jour chaque seconde. Les couleurs du sol indiquent la charge des antennes ; un arc violet montre un handover réel, des pointillés orange un handover prédit par l'IA ; un anneau orange ou rouge signale une anomalie. On peut cliquer sur une antenne, un terminal ou le cœur, filtrer par slice, injecter une panne ou changer la charge.

![Jumeau numérique](docs/screenshots/readme/02_jumeau.png)

<details>
<summary>Fonctionnement du jumeau</summary>

* **Données venant uniquement du backend** : `GET /api/network/topology`, `/api/network/gnbs`, `/ues`, `/links`, `/events`, `POST /api/network/nodes/{id}/state` (maintenance) et le flux `WebSocket /ws/live`. Aucune position n'est inventée par le navigateur.
* **Démonstration** : topologie simulée (3 gNB). **Réseau réel** : topologie du laboratoire (`data/topology_lab_real.json`) ; les gNB vus dans les mesures sont ajoutés automatiquement ; les terminaux sont placés de façon schématique autour de leur gNB, car UERANSIM ne fournit pas de position (c'est indiqué dans l'inspecteur).
* **3D ou 2D** : la 3D passe seule en vue 2D si WebGL est absent ou échoue, et s'allège si un rendu logiciel est détecté (VirtualBox sans accélération). `/twin?view=2d` force la vue légère.
* **Liens** : une alerte ou une prédiction ouvre le jumeau sur le terminal (`/twin?select=ue-007`) ; depuis un terminal, on ouvre son chemin dans l'architecture 5G.
</details>

#### Architecture 5G

Comment le cœur 5G fonctionne de l'intérieur : AMF, SMF, UPF, AUSF, UDM, UDR, NRF, PCF, NSSF. Huit procédures sont animées pas à pas (enregistrement, authentification, session PDU, SMF ↔ UPF, données, handover, slicing, sécurité). Les couleurs distinguent ce qui est **réel et vérifié**, **réel non vérifié**, **simulé** ou **illustratif**. Aucune adresse ni aucun port n'est inventé.

![Architecture 5G : chemin des données d'un terminal](docs/screenshots/readme/03_architecture.png)

#### Données · atelier 14

Toutes les mesures au même format : filtres par slice et par terminal, graphiques, qualité de chaque colonne, export CSV pour Kaggle.

![Données](docs/screenshots/readme/04_donnees.png)

### Comprendre avec l'IA

#### Handover · atelier 24

Quel terminal va changer d'antenne dans les 5 prochaines secondes, et vers laquelle. Le graphique superpose la probabilité prédite et les changements réellement observés.

![Prédiction de handover](docs/screenshots/readme/05_handover.png)

#### Anomalies · atelier 25

L'IA repère les mesures inhabituelles et propose leur type. Une alerte est une **suspicion**, jamais une attaque confirmée. Chaque alerte se suit (nouvelle, en analyse, résolue) et possède sa preuve dans la blockchain.

![Détection d'anomalies](docs/screenshots/readme/06_anomalies.png)

#### Optimisation · atelier 26

L'IA prévoit la demande des 30 prochaines secondes et propose une répartition de la capacité entre les slices. On simule d'abord l'effet ; rien n'est appliqué sans confirmation.

![Optimisation des ressources](docs/screenshots/readme/07_optimisation.png)

#### IA générative · atelier 23

Génère des mesures, des profils de terminaux, du trafic ou des configurations de slices, puis vérifie qu'ils ressemblent aux vraies données (test KS, corrélations).

![IA générative](docs/screenshots/readme/08_ia_generative.png)

### Laboratoires

#### Security Center · atelier 27

Un laboratoire d'attaques **contrôlées et simulées** : DoS, usurpation d'adresse IP, terminal non autorisé. Le déroulé est toujours le même : référence → attaque → détection → protection proposée → confirmation → résultat.

<table>
<tr>
<td width="50%"><img src="docs/screenshots/readme/09_security_attaque.png" alt="Attaque DoS en cours"><br><b>Pendant l'attaque</b> : les paquets rouges saturent l'UPF, la latence et les pertes explosent.</td>
<td width="50%"><img src="docs/screenshots/readme/10_security_resultat.png" alt="Résultat de la protection"><br><b>Après la protection</b> : les barres vertes reviennent près de la référence grise.</td>
</tr>
</table>

Détecter n'est pas protéger : l'IA alerte, le **firewall** et les **ACL** bloquent. Les règles se modifient, se testent sur un paquet et s'annulent en un clic ; elles s'exportent vers nftables pour la VM, sans jamais être appliquées seules par le backend.

![Règles du firewall](docs/screenshots/readme/11_security_regles.png)

#### Blockchain · atelier 21

Seule l'**empreinte SHA-256** d'un événement est scellée ; son contenu reste à part. Vérifier = recalculer l'empreinte et la comparer.

<table>
<tr>
<td width="50%"><img src="docs/screenshots/readme/12_blockchain_integre.png" alt="Vérification intègre"><br><b>Intègre</b> : le contenu correspond à l'empreinte scellée.</td>
<td width="50%"><img src="docs/screenshots/readme/13_blockchain_falsification.png" alt="Falsification détectée"><br><b>Falsification détectée</b> : une seule valeur modifiée suffit.</td>
</tr>
</table>

Deux niveaux : un registre local (partout) et **Hyperledger Fabric 2.5** à deux organisations sur la VM Ubuntu. Quatre verdicts possibles : intègre, falsification détectée, transaction en attente, Fabric indisponible.

![Réseau Hyperledger Fabric](docs/screenshots/readme/14_blockchain_fabric.png)

#### Integration Lab · atelier 28

Le scénario complet en 15 étapes : un terminal se connecte, s'authentifie, ouvre une session, reçoit une slice ; le trafic est mesuré ; l'IA analyse et prédit ; une attaque est simulée puis détectée ; l'opératrice confirme la protection ; la décision est scellée puis vérifiée. Chaque étape indique sa source : **réel**, **jumeau**, **simulé** ou **opérateur**.

![Integration Lab](docs/screenshots/readme/15_integration_lab.png)

#### Déploiement · ateliers 9 à 12

Où tourne chaque composant (application, cœur 5G, Fabric, Edge), les conteneurs Docker, et la comparaison entre un traitement **Edge** (près de l'antenne) et un traitement **central**.

![Déploiement, Docker et Edge](docs/screenshots/readme/16_deploiement.png)

#### Quantique · atelier 22

Le même problème d'allocation résolu par quatre méthodes, dont un algorithme quantique (QAOA) simulé sur processeur classique.

![Optimisation quantique](docs/screenshots/readme/17_quantique.png)

### Pour apprendre et régler

| Mode Débutant / Technique et dictionnaire | Paramètres |
|---|---|
| ![Dictionnaire des métriques](docs/screenshots/readme/19_dictionnaire.png) | ![Paramètres](docs/screenshots/readme/18_parametres.png) |
| **Débutant** affiche l'objectif de chaque page ; **Technique** montre protocoles, adresses et règles. Le **Dictionnaire** explique chaque métrique (latence, RSRP, F1, MAE…). | Source de données, état des modèles, test sur les mesures réelles, recalibrage, connexions. |

L'interface s'adapte au téléphone (menu latéral en tiroir).

---

## 4. L'intelligence artificielle en détail

### Du notebook à la prédiction en direct

```mermaid
flowchart LR
    D["Données<br/>synthetic_demo, Kaggle ou real_5g"] --> F["features.py<br/>variables d'entrée"]
    F --> T["training.py<br/>comparaison de modèles"]
    T --> A["artifacts/<br/>.joblib + metadata.json"]
    A --> B["Backend<br/>même features.py"]
    B --> P["Prédictions chaque seconde<br/>jumeau, alertes, recommandations"]
```

Le **même code** (`nexus_core`) prépare les données sur Kaggle et dans le backend : un modèle entraîné voit exactement les mêmes variables en production. Les métriques affichées dans l'interface viennent des fichiers `metadata.json` réellement produits par l'entraînement.

### Les modèles

| Atelier | Question | Modèle retenu | Résultats (données synthétiques, terminaux jamais vus) | Comparaison |
|---|---|---|---|---|
| 24 | Ce terminal changera-t-il d'antenne dans 5 s ? | Régression logistique (comparée à RF et HGB) | F1 0,587 · ROC-AUC 0,959 · faux positifs 3,0 % | règle « voisine > serveuse » : F1 0,477 |
| 25 | Cette mesure est-elle anormale ? | Isolation Forest (non supervisé) | F1 0,676 · AUC 0,963 · rappel 0,79 | LOF F1 0,850 · RF supervisé F1 0,955 |
| 25 | De quel type d'anomalie s'agit-il ? | Random Forest | F1 DDoS 0,92 · latence 0,98 · UPF 1,00 · **perte de signal 0,34** | — |
| 26 | Quelle demande dans 30 s ? | Random Forest | MAE 15,0 Mbit/s · MAPE 8,1 % | persistance : MAE 17,7 · MAPE 9,5 % |
| 22 | Quelle allocation est optimale ? | QAOA p = 2 (9 qubits, simulé) | même optimum que la recherche exhaustive, ~1 s contre < 1 ms | exhaustif = référence |
| 23 | Les données générées sont-elles réalistes ? | Copule gaussienne | KS moyen 0,019 · écart des corrélations < 0,07 → validé | — |

Ces résultats sont obtenus sur des **données synthétiques** : ils ne doivent pas être présentés comme des résultats sur le réseau réel.

### Choix importants

* **Pas de fuite de données** : le test se fait sur des terminaux absents de l'entraînement (découpage par scénario et par terminal) ; la demande est testée dans l'ordre chronologique.
* **Seulement des grandeurs mesurables sur le réseau réel** pour les anomalies (latence, gigue, pertes, débit, CPU, mémoire) : le modèle reste valable en mode `real_5g`. Conséquence assumée : la perte de signal radio, qui se voit surtout dans le RSRP, est mal reconnue.
* **Moins de fausses alertes** : une alerte n'est levée que si 2 mesures sur 3 dépassent le seuil.
* **7 catégories lisibles** dans le Security Center (normal, congestion, latence, suspicion de DoS, surcharge UPF, perte de paquets, non classifié) : quand le classifieur hésite, des règles d'interprétation explicites prennent le relais et l'interface l'indique.
* **Passage au réel** : Paramètres → « Évaluer sur les mesures réelles » mesure la dérive (test KS) ; « Recalibrer le seuil » ajuste la détection après 10 minutes de trafic normal ; ou ré-entraînement sur Kaggle avec `DATA_SOURCE = "real_5g"`.

---

## 5. Démarrer sur Windows

Prérequis : Python 3.10 à 3.13, Node.js 20 ou plus.

Méthode rapide (ouvre le backend dans une deuxième fenêtre puis lance l'interface) :

```powershell
powershell -ExecutionPolicy Bypass -File tools\dev_windows.ps1
```

Méthode manuelle :

```powershell
# Terminal 1 : backend
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
.\.venv\Scripts\python -m uvicorn app.main:app --host 0.0.0.0 --port 8000

# Terminal 2 : interface
cd frontend
npm install
npm run dev
```

Ouvrir **http://localhost:5173**. API et documentation : http://127.0.0.1:8000/docs.

Si `backend/artifacts/` est vide au premier lancement, le backend génère le jeu synthétique et **entraîne les modèles localement** (environ 40 s) avec le même code que Kaggle : l'application fonctionne même sans Kaggle.

---

## 6. Entraîner les modèles sur Kaggle

1. Kaggle → **Code → New Notebook → File → Import Notebook** → `kaggle/notebooks/5G_Nexus_All_Workshops.ipynb` (conseillé) ou un notebook par atelier.
2. Dans la première cellule, `RUN = [...]` choisit les ateliers, par exemple `RUN = ["A24", "A25", "A26"]`.
3. Processeur **CPU** suffisant ; Internet inutile.
4. **Run All** : le notebook installe une copie exacte de `nexus_core`, génère les données si aucun jeu n'est attaché, entraîne, compare, trace et exporte.
5. Onglet **Output** → télécharger `artifacts.zip` → décompresser dans `backend/artifacts/`.
6. Noter la version de scikit-learn affichée en cellule 1 et la fixer dans `backend/requirements.txt` (`scikit-learn==X.Y.Z`) pour que les modèles se chargent sur la VM.

<details>
<summary>Les notebooks et leurs sorties</summary>

| Notebook | Entrées | Sorties principales |
|---|---|---|
| `A14_5G_Data_Exploration_and_Preprocessing` | mesures (synthétique, Kaggle QoS, réel) | `clean_network_metrics.csv`, dictionnaire, rapport qualité, figures |
| `A20_5G_Digital_Twin_Scenarios` | simulateur + `real_network_metrics.csv` (option) | `scenario_comparison.csv`, `twin_vs_real.csv` |
| `A22_Classical_vs_Quantum_Optimization` | 3 cas de demande | `quantum_classical_comparison.csv`, convergence QAOA |
| `A23_Generative_5G_Data` | mesures de référence | `generated_*.csv`, `generated_slice_config.json`, validation |
| `A24_Handover_Prediction` | mesures de mobilité | `handover_pipeline.joblib`, matrice de confusion, ROC |
| `A25_5G_Anomaly_Detection` | mesures + étiquettes | `anomaly_pipeline.joblib`, `anomaly_classifier.joblib`, rapport |
| `A26_Dynamic_Resource_Optimization` | séries par slice | `resource_prediction_pipeline.joblib`, avant / après |

`DATA_SOURCE` en tête de notebook : `"synthetic_demo"` (défaut), `"kaggle_dataset"` (CSV ajoutés avec *Add Data*) ou `"real_5g"` (export des mesures réelles depuis Paramètres).

Après une modification de `nexus_core` : `python tools/build_notebooks.py --run` régénère et exécute les notebooks.
</details>

---

## 7. Passer aux mesures réelles

1. Copier `collector/` sur VM1 (Open5GS) et VM2 (UERANSIM), puis `cp collector_config.example.json collector_config.json` : adresse du backend, interfaces `uesimtunX`, IMSI → slice, chemins des journaux.
2. Tester sans rien envoyer : `python3 nexus_collector.py --mode ue --dry-run --once`
3. Lancer `--mode core` sur VM1 et `--mode ue` sur VM2.
4. Interface : Paramètres → Source de données → **Réseau réel**. Tant qu'aucune mesure n'arrive, l'en-tête indique « en attente du collecteur ».
5. Paramètres → **Évaluer sur les mesures réelles**, puis **Recalibrer le seuil** si les alertes sont trop nombreuses.

| Le collecteur mesure | Comment |
|---|---|
| latence, gigue, pertes | `ping -I uesimtunX` vers le réseau de données |
| débit | `iperf3` lié à l'adresse du terminal |
| CPU et mémoire du cœur | `psutil` ou `/proc` sur VM1 |
| handover, enregistrement, session, rejets d'authentification | journaux UERANSIM et Open5GS (AMF, SMF, AUSF, UDR) |
| état et adresses des fonctions réseau | `systemctl is-active` et `/etc/open5gs/*.yaml` (page Architecture 5G) |

Sans le laboratoire, la chaîne réelle se teste en rejouant un fichier :
`python3 collector/nexus_collector.py --replay data/synthetic/synthetic_anomalies.csv --backend http://127.0.0.1:8000`

Plan d'adressage et rôles de l'équipe : [docs/INTEGRATION_EQUIPE.md](docs/INTEGRATION_EQUIPE.md).

---

## 8. Déployer sur la VM Ubuntu

Recommandé : Ubuntu 22.04, 4 vCPU, 8 Go de RAM (Fabric compris), carte réseau host-only sur le réseau du laboratoire.

```bash
git clone https://github.com/khadijabensaad/5g-nexus-intelligence.git ~/5G-NEXUS
cd ~/5G-NEXUS
bash deploy/ubuntu/install.sh        # environnement Python, build de l'interface, service systemd
```

Interface : `http://<IP-VM>:8000` · journaux : `journalctl -u nexus-backend -f` · santé : `curl http://127.0.0.1:8000/api/health`.

<details>
<summary>VM sans Internet, ou avec Docker</summary>

**Sans Internet** : sur Windows, `npm run build` dans `frontend/` puis `powershell -File tools\prepare_offline_wheels.ps1`. Copier le dépôt avec `frontend/dist/` et `wheels/` sur la VM, puis :

```bash
bash deploy/ubuntu/install.sh --offline --no-frontend
```

L'application n'utilise aucune ressource externe (pas de CDN, polices système, icônes intégrées) : elle fonctionne hors ligne.

**Docker** : `docker compose up -d --build` → `http://<IP>:8000`. Docker ne lance que l'application 5G Nexus, pas le réseau 5G.
</details>

---

## 9. Blockchain, sécurité, Edge

**Hyperledger Fabric** (sur la VM du backend, Docker et Internet requis la première fois) :

```bash
bash deploy/fabric/setup_fabric.sh     # Org1 + Org2 + orderer, canal nexuschannel, chaincode nexusevents
bash deploy/fabric/fabric_proof.sh     # transaction + requêtes Org1 et Org2, preuves dans docs/proofs/fabric/
sudo systemctl restart nexus-backend   # le backend ancre alors les événements importants dans Fabric
```

**Cybersécurité réelle** (laboratoire isolé, avec l'étudiant B) : `deploy/security/dos_controlled.sh` (flot limité à 60 s et 200 Mbit/s, cibles du laboratoire uniquement) et `deploy/security/ue-unauthorized.yaml` (IMSI absent de la base).

**Edge** : `docker compose -f deploy/edge/compose.edge.yml up -d` sur VM2, puis `edge_target` et `central_target` dans la configuration du collecteur.

Guides complets : [Blockchain et Fabric](docs/GUIDE_BLOCKCHAIN_FABRIC.md) · [Cybersécurité](docs/GUIDE_CYBERSECURITY.md) · [Docker, Cloud, Edge](docs/GUIDE_DOCKER_CLOUD_EDGE.md).

---

## 10. Tests

```powershell
cd backend
.\.venv\Scripts\python tests\test_core.py    # 9 tests : simulateur, schéma, fuites, optimiseur, quantique, génératif, registre
.\.venv\Scripts\python tests\test_v3.py      # 9 tests : firewall, ACL, scénarios, IA, Fabric, architecture, intégration
cd ..\blockchain\chaincode\nexus-events
node test\mock_test.js                        # logique du chaincode, sans réseau Fabric
```

Ce qui a été exécuté et ce qui reste à prouver sur le laboratoire : [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md).

---

## 11. Réel, simulé ou illustratif ? Garde-fous

| Élément | Statut |
|---|---|
| Latence, gigue, débit, pertes en mode réseau réel | **mesurés** sur l'interface du terminal |
| RSRP et SINR en mode réel | **estimés** par le jumeau (UERANSIM ne simule pas la radio) |
| Attaques du Security Center | **simulées** dans un laboratoire isolé ; procédures réelles fournies |
| Hyperledger Fabric | **réel** une fois déployé ; sinon l'interface affiche « Fabric indisponible » |
| QAOA | **simulé** sur processeur classique |
| Kubernetes, O-RAN | **non déployés**, présentés comme tels |

Garde-fous appliqués dans l'application :

* les données synthétiques portent toujours la source `synthetic_demo`, affichée en permanence ;
* une anomalie n'est jamais présentée comme une attaque confirmée ;
* aucune action sur le réseau sans simulation préalable et confirmation (optimisation, règles de sécurité) ; les règles réelles passent par un script nftables à relire, avec retour arrière ;
* les configurations de slices générées sont validées mais jamais appliquées automatiquement ;
* chaque décision sensible est scellée dans la blockchain avec son auteur.

---

## 12. Limites

* UERANSIM ne simule pas de canal radio : RSRP / SINR des terminaux réels sont estimés et leur position est schématique.
* Les modèles entraînés sur données synthétiques dérivent sur le réel : on mesure la dérive (KS), puis on recalibre ou ré-entraîne.
* Le jumeau est un modèle simplifié (pas de simulation paquet par paquet) ; ses écarts avec Open5GS sont quantifiés.
* QAOA est limité à environ 16 qubits en simulation.
* La 3D demande WebGL ; sinon la vue 2D prend le relais.
* Hyperledger Fabric doit tourner sur la même VM que le backend.

---

## 13. Documentation

| Document | Contenu |
|---|---|
| [GUIDE_INSTALLATION_WINDOWS.md](docs/GUIDE_INSTALLATION_WINDOWS.md) | installation et mise à jour sous Windows |
| [GUIDE_INSTALLATION_UBUNTU.md](docs/GUIDE_INSTALLATION_UBUNTU.md) | VM Ubuntu, service, collecteurs |
| [INTEGRATION_EQUIPE.md](docs/INTEGRATION_EQUIPE.md) | adresses du laboratoire, ce que mesure le collecteur, tests avec l'équipe |
| [GUIDE_5G_ARCHITECTURE.md](docs/GUIDE_5G_ARCHITECTURE.md) | explorateur d'architecture |
| [GUIDE_CYBERSECURITY.md](docs/GUIDE_CYBERSECURITY.md) | scénarios, firewall, ACL, procédure réelle |
| [GUIDE_BLOCKCHAIN_FABRIC.md](docs/GUIDE_BLOCKCHAIN_FABRIC.md) | registre local, Fabric, preuves |
| [GUIDE_DOCKER_CLOUD_EDGE.md](docs/GUIDE_DOCKER_CLOUD_EDGE.md) | Docker, Edge, plan de déploiement |
| [data_dictionary.md](docs/data_dictionary.md) | les 28 colonnes du schéma commun |
| [CONFORMITE_28_ATELIERS.md](docs/CONFORMITE_28_ATELIERS.md) | état de chaque atelier du cahier des charges |
| [TEST_RESULTS.md](docs/TEST_RESULTS.md) | résultats des tests |
| [AUDIT_COMPLET_5G.md](docs/AUDIT_COMPLET_5G.md) | audit avant la version 3 |

Maquette et design system (couleurs, typographie IBM Plex Sans) : [fichier Figma](https://www.figma.com/design/0L2TpCDx3t036yZy7c0yDQ).

---

Projet fédérateur 5G · Institut Supérieur d'Informatique (ISI), Tunis · 2026