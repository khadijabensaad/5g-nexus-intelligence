# 5G Nexus Intelligence — Partie C (Données, IA, technologies émergentes)

Plateforme unique qui couvre les ateliers **14, 20, 21, 22, 23, 24, 25, 26** et la contribution IA/blockchain à l'**atelier 28**
du projet fédérateur 5G : Digital Twin 3D, prédiction de handover, détection d'anomalies, optimisation des slices,
blockchain, quantique simulé et IA générative, dans une seule application React + FastAPI.

**Principe clé : un seul schéma de données.** La plateforme tourne d'abord sur des **fake metrics** (`synthetic_demo`,
produites par le Digital Twin), puis sur les **métriques réelles** Open5GS/UERANSIM (`real_5g`, envoyées par le collecteur)
sans modifier les modèles. La source active est toujours affichée dans l'interface.

```
 Kaggle (notebooks A14…A26)  ──►  artifacts/*.joblib + metadata.json
                                          │
 collecteur (VM Open5GS / UERANSIM) ──►  FastAPI (VM Ubuntu 22.04)  ◄── Digital Twin (fake metrics)
   ping · iperf3 · psutil · logs           │  IA · blockchain · quantique · génératif · SQLite
                                          ▼
                              React (10 pages, scène 3D) :8000
```

---

## 1. Contenu du dépôt

```
5G-NEXUS/
├── backend/
│   ├── nexus_core/            ← logique partagée Kaggle + backend (numpy/pandas/scipy/sklearn)
│   │   ├── schema.py          A14  schéma commun, rapport qualité, nettoyage
│   │   ├── simulator.py       A20  Digital Twin : mobilité, radio 38.901, handover A3, QoS, anomalies
│   │   ├── generator.py       A14  génération des datasets synthetic_demo
│   │   ├── features.py        A24/25/26 feature engineering (identique entraînement/inférence)
│   │   ├── training.py        A24/25/26 comparaison de modèles + export pipelines
│   │   ├── evaluation.py      test sur métriques réelles : dérive KS, métriques, recalibrage
│   │   ├── quantum.py         A22  QUBO + exhaustif/glouton/recuit/QAOA simulé
│   │   ├── generative.py      A23  copule gaussienne, validation, profils UE, configs de slices
│   │   └── optimizer.py       A26  programmation linéaire + évaluation avant/après
│   ├── app/                   FastAPI : routes, hub temps réel, blockchain, SQLite, WebSocket
│   ├── artifacts/             modèles entraînés (.joblib + .metadata.json)
│   ├── tests/test_core.py     tests de validation
│   ├── requirements.txt · .env.example
├── frontend/                  React 18 + Vite + React Three Fiber + Framer Motion (10 pages, graphiques SVG maison)
├── kaggle/notebooks/          5G_Nexus_All_Workshops.ipynb (tout-en-un) + 7 notebooks individuels
├── data/synthetic/            dataset synthetic_demo (108 000 lignes) + schéma + manifeste
├── collector/                 collecteur de métriques réelles (stdlib Python, à copier sur les VM A/B)
├── blockchain/chaincode/      chaincode Hyperledger Fabric « nexusevents » (JavaScript)
├── deploy/                    install Ubuntu (systemd), Fabric, Docker
├── docs/                      dictionnaire de données, schéma SQL, intégration équipe, figures
└── tools/                     build des notebooks, scripts Windows
```

---

## 2. Démarrage rapide sur Windows (développement)

Prérequis : Python 3.10+ et Node.js 18+ (LTS 20 conseillé).

```powershell
# depuis la racine du dépôt — ouvre le backend dans une 2e fenêtre puis lance React
powershell -ExecutionPolicy Bypass -File tools\dev_windows.ps1
```
ou manuellement :
```powershell
cd backend
py -3 -m venv .venv ; .\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8000          # http://127.0.0.1:8000/docs
# autre terminal
cd frontend ; npm install ; npm run dev            # http://localhost:5173
```
Au premier démarrage, si `backend/artifacts/` est vide, le backend génère le dataset synthétique et
**entraîne les modèles localement** (≈ 40 s) avec le même code que Kaggle : l'application fonctionne
immédiatement, même sans Kaggle.

---

## 3. Kaggle : entraîner les modèles

1. Kaggle → **Code → New Notebook → File → Import Notebook** → importer
   **`5G_Nexus_All_Workshops.ipynb`** (tous les ateliers, conseillé) ou un notebook individuel de `kaggle/notebooks/`.
   Dans le notebook unique, la variable `RUN` (cellule 0) choisit les ateliers à exécuter, ex. `RUN = ["A24", "A25", "A26"]`.
2. Accélérateur : **CPU** suffit. Internet : inutile (sauf option Qiskit / datasets externes).
3. **Run All**. Chaque notebook embarque une copie exacte de `nexus_core` (cellule 1), génère les données
   `synthetic_demo` s'il n'y a pas de dataset attaché, entraîne, compare, trace, et exporte dans `/kaggle/working/artifacts/`.
4. Onglet **Output** → télécharger `artifacts.zip` → décompresser dans `backend/artifacts/`.
5. Noter la version **scikit-learn** affichée en cellule 1 et la fixer dans `backend/requirements.txt`
   (`scikit-learn==X.Y.Z`) pour que les `.joblib` Kaggle se chargent sur la VM.

| Notebook | Entrées | Sorties principales |
|---|---|---|
| `A14_5G_Data_Exploration_and_Preprocessing` | métriques (synthétique / Kaggle QoS / réel) | `clean_network_metrics.csv`, `data_dictionary.md`, `data_quality_report.json`, figures |
| `A20_5G_Digital_Twin_Scenarios` | simulateur + `real_network_metrics.csv` (option) | `scenario_comparison.csv`, `twin_vs_real.csv` |
| `A22_Classical_vs_Quantum_Optimization` | 3 cas de demande | `quantum_classical_comparison.csv`, convergence QAOA |
| `A23_Generative_5G_Data` | métriques de référence | `generated_*.csv`, `generated_slice_config.json`, `synthetic_data_validation.json` |
| `A24_Handover_Prediction` | métriques mobilité | `handover_pipeline.joblib` + metadata, matrice de confusion, ROC |
| `A25_5G_Anomaly_Detection` | métriques + labels | `anomaly_pipeline.joblib`, `anomaly_classifier.joblib`, rapport d'alertes |
| `A26_Dynamic_Resource_Optimization` | séries par slice | `resource_prediction_pipeline.joblib`, avant/après |

Changer `DATA_SOURCE` en tête de notebook : `"synthetic_demo"` (défaut), `"kaggle_dataset"` (CSV uploadés via *Add Data*)
ou `"real_5g"` (fichier `real_network_metrics.csv` exporté depuis Settings → ré-entraînement sur le réseau réel).

Régénérer les notebooks après modification de `nexus_core` : `python tools/build_notebooks.py --run` (les exécute aussi en local).

### Résultats obtenus sur `synthetic_demo` (test sur UE jamais vus, à NE PAS présenter comme réels)

| Atelier | Modèle retenu | Résultats test | Baseline |
|---|---|---|---|
| 24 Handover (≤ 5 s) | Régression logistique (vs RF, HGB) | F1 0,587 · ROC-AUC 0,959 · FPR 3,0 % | règle « voisine > serveuse » : F1 0,477 |
| 25 Anomalies | Isolation Forest (non supervisé) | F1 0,676 · AUC 0,963 · rappel 0,79 | LOF F1 0,850 ; RF supervisé F1 0,955 |
| 25 Type d'anomalie | Random Forest | F1 ddos 0,92 · latency 0,98 · upf 1,00 · **signal_drop 0,34** | — |
| 26 Demande à +30 s | Random Forest | MAE 15,0 Mbps · MAPE 8,1 % | persistance : MAE 17,7 · MAPE 9,5 % |
| 22 Quantique | QAOA p=2 (9 qubits) | même optimum que l'exhaustif, ~1 s contre < 1 ms | exhaustif = référence |
| 23 Génératif | Copule gaussienne | KS moyen 0,019 · écart corrélations < 0,07 → VALIDÉ | — |

`signal_drop` est mal reconnu volontairement : le détecteur n'utilise que des grandeurs **mesurables sur le réseau réel**
(pas le RSRP), pour rester valide en mode `real_5g`. C'est une limite à discuter dans le rapport.

---

## 4. Déploiement sur la VM Ubuntu 22.04 (VirtualBox)

### 4.1 Réseau VirtualBox
Carte 1 = NAT (Internet), carte 2 = **réseau privé hôte** `vboxnet0` (ex. VM-C `192.168.56.10`).
Détails et plan d'adressage des 3 VM : [`docs/INTEGRATION_EQUIPE.md`](docs/INTEGRATION_EQUIPE.md).

### 4.2 Installation (VM avec Internet)
```bash
git clone <votre-dépôt> ~/5G-NEXUS   # ou copie du dossier (WinSCP / dossier partagé)
cd ~/5G-NEXUS
bash deploy/ubuntu/install.sh        # venv, dépendances, tests, build React (Node 20), service systemd
```
Résultat : `http://192.168.56.10:8000` (interface) et `/docs` (API). Logs : `journalctl -u nexus-backend -f`.

### 4.3 VM sans Internet
Sur Windows : `npm run build` dans `frontend/` puis `powershell -File tools\prepare_offline_wheels.ps1`.
Copier le dépôt **avec** `frontend/dist/` et `wheels/` sur la VM, puis :
```bash
bash deploy/ubuntu/install.sh --offline --no-frontend
```
L'application n'utilise aucune ressource externe (pas de CDN, polices système, icônes SVG intégrées) : elle fonctionne hors ligne.

### 4.4 Alternative Docker
```bash
docker compose up -d --build     # http://<IP>:8000
```

### 4.5 Validation sur la VM
```bash
curl http://127.0.0.1:8000/api/health                 # {"status":"ok", "models":"ready", ...}
cd backend && .venv/bin/python -m pytest -q tests      # 8 tests
```
Puis dans l'interface : Overview s'anime, Digital Twin affiche la scène 3D, injecter une anomalie →
elle apparaît dans Anomaly Center et dans Blockchain Explorer.

---

## 5. Passer des fake metrics aux métriques réelles

1. Copier `collector/` sur la VM UERANSIM et la VM Open5GS, créer `collector_config.json` à partir de l'exemple
   (IP du backend, interfaces `uesimtunX`, IMSI → slice, chemins des logs).
2. Tester sans rien envoyer : `python3 nexus_collector.py --mode ue --dry-run --once`
3. Lancer : `--mode ue` (UERANSIM) et `--mode core` (Open5GS).
4. Dans **Settings** : basculer sur **Real 5G**. L'en-tête affiche « Real 5G » ; tant qu'aucune mesure n'arrive : « En attente du collecteur ».
5. **Settings → Évaluer sur real_5g** : dérive synthétique→réel (KS), taux d'alertes, métriques si des labels existent.
6. Si le taux d'alertes est trop élevé : 10 min de trafic normal puis **Recalibrer le seuil**, ou exporter
   `real_network_metrics.csv` et ré-entraîner sur Kaggle avec `DATA_SOURCE = "real_5g"`.

Sans réseau disponible, la chaîne réelle se teste en rejouant un CSV :
`python3 collector/nexus_collector.py --replay data/synthetic/synthetic_anomalies.csv --backend http://127.0.0.1:8000`

---

## 6. Version 3 — laboratoires et intégration

| Page | Atelier | Ce qu'elle prouve | Guide |
|---|---|---|---|
| Security Center | 27 | DoS, usurpation, UE non autorisé ; firewall, ACL, anti-usurpation ; IA en 7 catégories ; avant / après ; export nftables | `docs/GUIDE_CYBERSECURITY.md` |
| Blockchain | 21 | pipeline Événement → SHA-256 → Transaction → Bloc → Vérification ; Fabric 2 organisations ; audit | `docs/GUIDE_BLOCKCHAIN_FABRIC.md` |
| Architecture 5G | 28 | NF du cœur, plans de contrôle et utilisateur, procédures animées, état réel des NF | `docs/GUIDE_5G_ARCHITECTURE.md` |
| Integration Lab | 28 | 15 étapes de l'UE à la preuve blockchain, source de chaque étape | — |
| Déploiement | 9–12 | application vs réseau 5G, conteneurs, Edge vs central | `docs/GUIDE_DOCKER_CLOUD_EDGE.md` |

Mode **Débutant / Technique** et **Dictionnaire** des métriques dans la barre du haut.

Audit et preuves : `docs/AUDIT_COMPLET_5G.md`, `docs/MISSING_FEATURES.md`, `docs/ROADMAP_IMPLEMENTATION.md`, `docs/CONFORMITE_28_ATELIERS.md`, `docs/TEST_RESULTS.md`.

Hyperledger Fabric (VM Ubuntu) :

```bash
bash deploy/fabric/setup_fabric.sh      # Org1 + Org2 + orderer, canal nexuschannel, chaincode nexusevents
bash deploy/fabric/fabric_proof.sh      # transaction + requêtes, preuves dans docs/proofs/fabric/
```

Tests : `python tests/test_core.py`, `python tests/test_v3.py`, `node blockchain/chaincode/nexus-events/test/mock_test.js`.

## 7. Interface (version 2 — thème clair)

Captures : [`docs/screenshots/`](docs/screenshots). Navigation regroupée et repliable : **Supervision** (Vue d'ensemble,
Jumeau numérique, Données), **Intelligence** (Handover, Anomalies, Optimisation, IA générative), **Laboratoires**
(Blockchain, Quantique), **Paramètres**. Sur mobile, le menu devient un tiroir.

| Page | Question à laquelle elle répond | Essentiel / détail à la demande |
|---|---|---|
| Vue d'ensemble | Quel est l'état du réseau ? | 4 indicateurs, jumeau compact, événements récents, slices · objectifs |
| Jumeau numérique | Comment le réseau est-il organisé ? | Scène 3D ou 2D isométrique · inspecteur au clic, scénario, injection d'anomalies |
| Données | Comment évoluent les mesures ? | Filtres, 2 graphiques, table, export · qualité par colonne |
| Handover | Quel terminal va changer d'antenne ? | UE → gNB actuel → gNB cible, probabilité, prédit vs observé · évaluation du modèle |
| Anomalies | Que faut-il surveiller ? | Critiques d'abord, détail, statut, chronologie · rapport |
| Optimisation | Comment répartir les ressources ? | Actuelle vs recommandée, simulation obligatoire, confirmation · journal |
| IA générative | Quelles données puis-je générer ? | Génération, verdict, distributions, export · répartition des slices |
| Blockchain | Quels événements sont enregistrés ? | Blocs chaînés, vérification SHA-256, démonstration de falsification · contenu hors chaîne |
| Quantique | Quelle allocation est optimale ? | 4 solveurs sur le même QUBO · convergence, matrice |
| Paramètres | — | Onglets : source, modèles (test sur le réel), connexions, branchement du labo |

### Jumeau numérique : fonctionnement

* **Données backend uniquement.** `GET /api/network/topology` (cœur, gNB, UE, liens, mode), `/api/network/gnbs`,
  `/ues`, `/links`, `/events`, `POST /api/network/nodes/{id}/state` (maintenance), et le flux `WebSocket /ws/live`
  (repli automatique en polling HTTP). Aucune position aléatoire côté navigateur.
* **Deux modes, même vue.** Démonstration : topologie simulée (3 gNB), positions issues du simulateur.
  Réseau réel : topologie du laboratoire (`data/topology_lab_real.json` — VM1 Open5GS 192.168.163.129,
  VM2 UERANSIM 192.168.163.128) ; les gNB vus dans les mesures sont ajoutés automatiquement ; les UE sont placés
  de façon schématique autour de leur gNB (UERANSIM ne fournit pas de localisation, c'est indiqué dans l'inspecteur).
* **Interactions.** Rotation / zoom / déplacement, clic sur gNB · UE · cœur (inspecteur), mise en avant des liens
  de la sélection, filtre par slice, couches (liens, trafic, étiquettes), recentrage, handover animé (arc violet
  ancien → nouveau gNB), handover prédit (pointillés orange, décision du modèle A24), anomalies (anneau orange / rouge,
  détection du modèle A25), métriques temps réel.
* **3D ou 2D.** La 3D (React Three Fiber) passe automatiquement en vue 2D isométrique si WebGL est absent ou échoue,
  et s'allège si un rendu logiciel est détecté (VirtualBox sans accélération 3D). Le bouton 3D / 2D permet de forcer
  la vue légère ; l'adresse `/twin?view=2d` aussi.
* **Liens entre ateliers.** Une alerte ou une prédiction ouvre le jumeau avec le terminal sélectionné
  (`/twin?select=ue-007`) ; l'inspecteur renvoie vers l'historique handover ou l'alerte.

### Figma

Fichier « 5G Nexus — Design system & écrans » : variables (couleurs, rayons, syntaxe CSS `var(--…)`),
styles de texte IBM Plex Sans et planche des fondations. https://www.figma.com/design/0L2TpCDx3t036yZy7c0yDQ

## 8. Garde-fous

* Les données synthétiques portent toujours `source = synthetic_demo` ; l'interface affiche la source active en permanence.
* Les métriques affichées dans les pages modèles viennent des fichiers `metadata.json` réellement produits par l'entraînement.
* Une alerte = comportement atypique, jamais présentée comme une attaque confirmée.
* *Apply Recommendation* ne modifie le réseau que via l'API autorisée de l'équipe B/A ; sinon l'UI indique « simulation uniquement ».
* Les configurations de slices générées sont validées mais jamais appliquées automatiquement.
* QAOA est simulé classiquement ; la comparaison avec le classique est présentée honnêtement.

## 9. Limites à mentionner dans le rapport

* UERANSIM ne simule pas de canal radio : RSRP/SINR des UE réels sont estimés par le Digital Twin et leur position est schématique.
* Les modèles entraînés sur données synthétiques subissent une dérive sur le réel : on la mesure (KS) et on recalibre / ré-entraîne.
* Le Digital Twin est un modèle simplifié (pas de simulation au niveau paquet) ; ses écarts avec Open5GS sont quantifiés par la page de comparaison.
* QAOA limité à ~16 qubits en simulation par vecteur d'état.
