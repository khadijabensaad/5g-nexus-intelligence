# 5G Nexus Intelligence

**Plateforme de supervision intelligente d'un réseau 5G de laboratoire** : jumeau numérique, intelligence artificielle, cybersécurité et blockchain, dans une seule interface.

Projet fédérateur 5G · ISI Tunis · Partie C (données, IA, technologies émergentes) · Khadija Bensaad

![Vue d'ensemble de 5G Nexus](docs/screenshots/readme/01_vue_ensemble.png)

---

## En bref

- **Observer** le réseau : antennes, terminaux, slices et mesures en temps réel, en 2D ou en 3D.
- **Prévoir** grâce à l'IA : changements d'antenne, comportements anormaux, besoins en capacité.
- **Protéger** : tester des attaques dans un laboratoire isolé, appliquer un firewall et des ACL, comparer avant / après.
- **Prouver** : chaque événement important est scellé dans une blockchain ; toute modification est détectée.

L'application fonctionne avec des **mesures simulées** (aucun matériel nécessaire) puis avec les **mesures réelles** du laboratoire Open5GS / UERANSIM. Les mêmes modèles et la même interface servent dans les deux cas.

---

## Comment ça marche

```mermaid
flowchart LR
    UE["UE<br/>UERANSIM"] --> GNB["gNB<br/>VM2 · 192.168.163.128"] --> CORE["Cœur 5G Open5GS<br/>VM1 · 192.168.163.129"]
    UE -. ping, iperf3 .-> COL["Collecteur<br/>mesures + journaux"]
    CORE -. CPU, logs, état des NF .-> COL
    TWIN["Jumeau numérique<br/>mode démonstration"] -. mesures simulées .-> API
    COL -- mesures réelles --> API["Backend<br/>FastAPI"]
    KAGGLE["Kaggle<br/>entraînement"] -- modèles --> IA
    API --> IA["IA<br/>handover · anomalies · optimisation"]
    API --> SEC["Security Center<br/>firewall · ACL"]
    API --> BC["Blockchain<br/>SHA-256 · Hyperledger Fabric"]
    API --> UI["Interface React<br/>navigateur"]
```

| Mode | D'où viennent les mesures | Quand l'utiliser |
|---|---|---|
| **Démonstration** | le jumeau numérique simule 3 antennes et 24 terminaux | développement, présentation sans le laboratoire |
| **Réseau réel** | le collecteur, installé sur les VM Open5GS et UERANSIM | tests sur le vrai réseau de l'équipe |

La source active est toujours affichée en haut à droite : une donnée simulée n'est jamais présentée comme une mesure.

---

## Visite guidée

### Superviser

#### Jumeau numérique · atelier 20

Une copie virtuelle du réseau, mise à jour chaque seconde. Les couleurs indiquent la charge des antennes ; les arcs montrent les changements d'antenne, réels ou prédits. On peut cliquer sur une antenne ou un terminal, injecter une panne ou changer la charge.

![Jumeau numérique](docs/screenshots/readme/02_jumeau.png)

#### Architecture 5G

Comment le cœur 5G fonctionne de l'intérieur : AMF, SMF, UPF, AUSF, UDM, NRF, PCF, NSSF. Huit procédures sont animées pas à pas (enregistrement, authentification, session de données, handover…). Les couleurs disent ce qui est **réel et vérifié**, **réel mais non vérifié**, **simulé** ou **illustratif**.

![Architecture 5G : chemin des données d'un terminal](docs/screenshots/readme/03_architecture.png)

#### Données · atelier 14

Toutes les mesures au même format (28 colonnes) : filtres par slice et par terminal, graphiques, qualité des données, export CSV pour Kaggle.

![Données](docs/screenshots/readme/04_donnees.png)

### Comprendre avec l'IA

#### Handover · atelier 24

Quel terminal va changer d'antenne dans les 5 prochaines secondes, et vers laquelle. Le graphique compare la prédiction aux changements réellement observés.

![Prédiction de handover](docs/screenshots/readme/05_handover.png)

#### Anomalies · atelier 25

L'IA repère les mesures inhabituelles et propose leur type. Une alerte est une **suspicion**, pas une attaque confirmée. Chaque alerte se suit (nouvelle, en analyse, résolue) et possède sa preuve dans la blockchain.

![Détection d'anomalies](docs/screenshots/readme/06_anomalies.png)

#### Optimisation · atelier 26

L'IA prévoit la demande des 30 prochaines secondes et propose une répartition de la capacité entre les slices. On simule d'abord l'effet ; rien n'est appliqué sans confirmation.

![Optimisation des ressources](docs/screenshots/readme/07_optimisation.png)

#### IA générative · atelier 23

Génère des mesures et des configurations réalistes, puis vérifie qu'elles ressemblent aux vraies (test statistique KS, corrélations).

![IA générative](docs/screenshots/readme/08_ia_generative.png)

### Laboratoires

#### Security Center · atelier 27

Un laboratoire d'attaques **contrôlées et simulées** : DoS, usurpation d'adresse IP, terminal non autorisé. On voit l'attaque, la détection, la protection proposée, puis le résultat.

<table>
<tr>
<td width="50%"><img src="docs/screenshots/readme/09_security_attaque.png" alt="Attaque DoS en cours"><br><b>Pendant l'attaque</b> : les paquets rouges saturent l'UPF, la latence et les pertes explosent.</td>
<td width="50%"><img src="docs/screenshots/readme/10_security_resultat.png" alt="Résultat de la protection"><br><b>Après la protection</b> : les barres vertes reviennent près de la référence grise.</td>
</tr>
</table>

Les règles (firewall, ACL, anti-usurpation) se modifient, se testent sur un paquet et s'annulent en un clic. Elles s'exportent vers nftables pour la VM ; le backend ne les applique jamais seul.

![Règles du firewall](docs/screenshots/readme/11_security_regles.png)

#### Blockchain · atelier 21

Seule l'**empreinte SHA-256** d'un événement est scellée ; le contenu reste à part. Vérifier = recalculer l'empreinte et comparer.

<table>
<tr>
<td width="50%"><img src="docs/screenshots/readme/12_blockchain_integre.png" alt="Vérification intègre"><br><b>Intègre</b> : le contenu correspond à l'empreinte scellée.</td>
<td width="50%"><img src="docs/screenshots/readme/13_blockchain_falsification.png" alt="Falsification détectée"><br><b>Falsification détectée</b> : une seule valeur modifiée suffit.</td>
</tr>
</table>

Deux niveaux : un registre local (partout) et **Hyperledger Fabric 2.5** à deux organisations sur la VM Ubuntu.

![Réseau Hyperledger Fabric](docs/screenshots/readme/14_blockchain_fabric.png)

#### Integration Lab · atelier 28

Le scénario complet en 15 étapes : un terminal se connecte, le trafic est mesuré, l'IA analyse, une attaque est simulée et détectée, l'opératrice confirme la protection, la décision est scellée et vérifiée. Chaque étape indique sa source : **réel**, **jumeau**, **simulé** ou **opérateur**.

![Integration Lab](docs/screenshots/readme/15_integration_lab.png)

#### Déploiement · ateliers 9 à 12

Où tourne chaque composant (application, cœur 5G, Fabric, Edge), les conteneurs Docker et la comparaison entre un traitement **Edge** (près de l'antenne) et un traitement **central**.

![Déploiement, Docker et Edge](docs/screenshots/readme/16_deploiement.png)

#### Quantique · atelier 22

Le même problème d'allocation résolu par quatre méthodes, dont un algorithme quantique (QAOA) simulé sur processeur classique.

![Optimisation quantique](docs/screenshots/readme/17_quantique.png)

### Pour apprendre et régler

| Mode Débutant / Technique et dictionnaire | Paramètres |
|---|---|
| ![Dictionnaire des métriques](docs/screenshots/readme/19_dictionnaire.png) | ![Paramètres](docs/screenshots/readme/18_parametres.png) |
| Le mode **Débutant** affiche l'objectif de chaque page ; le mode **Technique** montre protocoles, adresses et règles. Le **Dictionnaire** explique chaque métrique simplement. | Choix de la source (démonstration ou réseau réel), état des modèles, évaluation sur les mesures réelles. |

L'interface s'adapte aussi au téléphone (menu latéral repliable).

---

## Démarrer en 5 minutes (Windows)

Prérequis : Python 3.10 à 3.13, Node.js 20 ou plus.

```powershell
# 1. Backend
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn app.main:app --host 0.0.0.0 --port 8000

# 2. Interface (deuxième terminal)
cd frontend
npm install
npm run dev
```

Ouvrir **http://localhost:5173**. L'API et sa documentation : http://127.0.0.1:8000/docs.

Au premier lancement, les modèles sont chargés depuis `backend/artifacts/` (ou entraînés localement s'ils sont absents).

<details>
<summary><b>Installer sur la VM Ubuntu 22.04 (VirtualBox)</b></summary>

```bash
git clone https://github.com/khadijabensaad/5g-nexus-intelligence.git ~/5G-NEXUS
cd ~/5G-NEXUS
bash deploy/ubuntu/install.sh      # service systemd, interface sur http://<IP-VM>:8000
```

Ou avec Docker : `docker compose up -d --build`. Détails : [GUIDE_INSTALLATION_UBUNTU.md](docs/GUIDE_INSTALLATION_UBUNTU.md).
</details>

<details>
<summary><b>Brancher le vrai réseau Open5GS / UERANSIM</b></summary>

1. Copier `collector/` sur VM1 et VM2, puis `cp collector_config.example.json collector_config.json` (adresse du backend, chemins des logs, UE).
2. VM1 : `python3 nexus_collector.py --config collector_config.json --mode core`
3. VM2 : `python3 nexus_collector.py --config collector_config.json --mode ue`
4. Interface : Paramètres → Source de données → **Réseau réel**.

Le collecteur n'utilise que la bibliothèque standard Python. Détails : [INTEGRATION_EQUIPE.md](docs/INTEGRATION_EQUIPE.md).
</details>

<details>
<summary><b>Déployer Hyperledger Fabric</b></summary>

Sur la VM Ubuntu, avec Docker et Internet :

```bash
bash deploy/fabric/setup_fabric.sh     # Org1 + Org2 + orderer, canal nexuschannel, chaincode nexusevents
bash deploy/fabric/fabric_proof.sh     # transaction + requêtes, preuves dans docs/proofs/fabric/
sudo systemctl restart nexus-backend
```

Détails : [GUIDE_BLOCKCHAIN_FABRIC.md](docs/GUIDE_BLOCKCHAIN_FABRIC.md).
</details>

<details>
<summary><b>Entraîner les modèles sur Kaggle</b></summary>

Importer `kaggle/notebooks/5G_Nexus_All_Workshops.ipynb`, choisir les ateliers avec `RUN = [...]` dans la première cellule, **Run All**, puis décompresser `artifacts.zip` dans `backend/artifacts/`. Le notebook utilise exactement le même code que le backend.

| Modèle | Atelier | Résultat (test sur des terminaux jamais vus, données synthétiques) |
|---|---|---|
| Prédiction de handover | 24 | F1 0,587 · AUC 0,959 |
| Détection d'anomalies (Isolation Forest) | 25 | rappel 0,79 · AUC 0,963 |
| Type d'anomalie (Random Forest) | 25 | F1 0,955 |
| Prévision de la demande | 26 | MAE 15 Mbit/s · MAPE 8,1 % |
</details>

<details>
<summary><b>Lancer les tests</b></summary>

```powershell
cd backend
.\.venv\Scripts\python tests\test_core.py      # 9 tests
.\.venv\Scripts\python tests\test_v3.py        # 9 tests : sécurité, Fabric, architecture, intégration
cd ..\blockchain\chaincode\nexus-events
node test\mock_test.js                          # logique du chaincode
```

Résultats détaillés : [TEST_RESULTS.md](docs/TEST_RESULTS.md).
</details>

---

## Réel, simulé ou illustratif ?

| Élément | Statut |
|---|---|
| Latence, gigue, débit, pertes en mode réseau réel | **mesurés** (ping, iperf3 sur l'interface du terminal) |
| Puissance radio (RSRP, SINR) en mode réel | **estimée** par le jumeau : UERANSIM ne simule pas la radio |
| Attaques du Security Center | **simulées** dans un laboratoire isolé ; procédures réelles fournies dans `deploy/security/` |
| Hyperledger Fabric | **réel** une fois déployé sur la VM ; sinon l'interface affiche « Fabric indisponible » |
| Algorithme quantique | **simulé** sur processeur classique |
| Kubernetes, O-RAN | **non déployés** ; présentés comme tels |

---

## Structure du dépôt

```
backend/      API FastAPI, services (IA, sécurité, blockchain, architecture), tests
  nexus_core/   simulateur, schéma de données, modèles, laboratoire de sécurité (partagé avec Kaggle)
frontend/     interface React (Vite, React Three Fiber, Framer Motion)
collector/    collecteur de mesures réelles pour les VM
blockchain/   chaincode Hyperledger Fabric « nexusevents »
deploy/       Ubuntu, Docker, Fabric, sécurité, Edge
kaggle/       notebooks d'entraînement
data/         jeu de données synthétique et topologie du laboratoire
docs/         guides, audit, conformité, captures
```

## Documentation

| Document | Contenu |
|---|---|
| [GUIDE_INSTALLATION_WINDOWS.md](docs/GUIDE_INSTALLATION_WINDOWS.md) | installation et mise à jour sous Windows |
| [GUIDE_INSTALLATION_UBUNTU.md](docs/GUIDE_INSTALLATION_UBUNTU.md) | VM Ubuntu, service, collecteurs |
| [GUIDE_CYBERSECURITY.md](docs/GUIDE_CYBERSECURITY.md) | scénarios, firewall, ACL, procédure réelle |
| [GUIDE_BLOCKCHAIN_FABRIC.md](docs/GUIDE_BLOCKCHAIN_FABRIC.md) | registre local, Fabric, preuves |
| [GUIDE_5G_ARCHITECTURE.md](docs/GUIDE_5G_ARCHITECTURE.md) | explorateur d'architecture |
| [GUIDE_DOCKER_CLOUD_EDGE.md](docs/GUIDE_DOCKER_CLOUD_EDGE.md) | Docker, Edge, déploiement |
| [CONFORMITE_28_ATELIERS.md](docs/CONFORMITE_28_ATELIERS.md) | état de chaque atelier du cahier des charges |
| [TEST_RESULTS.md](docs/TEST_RESULTS.md) | ce qui a été testé et ce qui reste à prouver |

## Limites

- La 3D (jumeau et architecture) demande un navigateur avec WebGL ; sinon la vue 2D prend le relais.
- Les modèles ont été entraînés sur des données synthétiques : leurs performances sur le réseau réel doivent être mesurées (bouton « Évaluer sur les mesures réelles »).
- Hyperledger Fabric doit tourner sur la même VM que le backend.

---

Projet fédérateur 5G · Institut Supérieur d'Informatique (ISI), Tunis · 2026
