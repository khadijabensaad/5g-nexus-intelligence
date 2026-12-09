# 5G Nexus Intelligence

**Plateforme de supervision intelligente d'un réseau 5G de laboratoire** : jumeau numérique, intelligence artificielle, cybersécurité et blockchain, dans une seule application web.

Projet fédérateur 5G · ISI Tunis · Partie C (données, IA, technologies émergentes) · Khadija Bensaad

<p align="center">
  <a href="docs/media/video/5G-Nexus-demo.mp4"><img src="docs/media/gif/01_vue_ensemble.gif" width="900" alt="5G Nexus en fonctionnement : vue d'ensemble du réseau"></a>
  <br><sub>▶ L'application en fonctionnement · cliquer pour la <b>démonstration complète (5 min 17 s)</b></sub>
</p>

### Pourquoi ce projet ?

Un opérateur 5G doit tenir des promesses très différentes sur un même réseau : du haut débit pour la vidéo, une latence minimale pour l'industrie, des millions d'objets connectés. Il doit aussi anticiper les déplacements des abonnés, repérer les attaques, et pouvoir prouver après coup ce qui a été décidé. 5G Nexus réunit ces quatre besoins dans un seul écran :

| Question de l'opérateur | Réponse de 5G Nexus |
|---|---|
| Mon réseau va-t-il bien, maintenant ? | un **jumeau numérique** qui montre antennes, terminaux et slices en direct |
| Que va-t-il se passer dans les prochaines secondes ? | une **IA** qui prévoit les handovers, repère les anomalies et anticipe la demande |
| Suis-je capable de contenir une attaque ? | un **Security Center** qui rejoue une attaque contrôlée, de la détection au résultat |
| Puis-je prouver ce qui a été décidé ? | une **blockchain** qui scelle chaque alerte et chaque décision |

Chaque partie ci-dessous est accompagnée d'une **vidéo de l'application en fonctionnement**, qui sert de preuve : voir [Démonstrations vidéo](#2-démonstrations-vidéo--une-preuve-par-partie).

---

## Sommaire

1. [En bref](#1-en-bref)
2. [Démonstrations vidéo : une preuve par partie](#2-démonstrations-vidéo--une-preuve-par-partie)
3. [Architecture : comment tout s'enchaîne](#3-architecture--comment-tout-senchaîne)
4. [Visite guidée de l'interface](#4-visite-guidée-de-linterface)
5. [L'intelligence artificielle en détail](#5-lintelligence-artificielle-en-détail)
6. [Démarrer sur Windows](#6-démarrer-sur-windows)
7. [Entraîner les modèles sur Kaggle](#7-entraîner-les-modèles-sur-kaggle)
8. [Passer aux mesures réelles](#8-passer-aux-mesures-réelles)
9. [Déployer sur la VM Ubuntu](#9-déployer-sur-la-vm-ubuntu)
10. [Blockchain, sécurité, Edge](#10-blockchain-sécurité-edge)
11. [Tests](#11-tests)
12. [Réel, simulé ou illustratif ? Garde-fous](#12-réel-simulé-ou-illustratif--garde-fous)
13. [Limites](#13-limites)
14. [Documentation](#14-documentation)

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

## 2. Démonstrations vidéo : une preuve par partie

Chaque fonctionnalité est montrée **en fonctionnement**, sous forme d'animation directement lisible sur GitHub et de vidéo HD.

<table>
<tr>
<td width="50%"><a href="docs/media/video/5G-Nexus-demo.mp4"><img src="docs/media/demo_complete.jpg" alt="Démonstration complète de 5G Nexus"></a><br><b>Démonstration complète</b> (5 min 17 s) : toutes les pages, de la supervision à la preuve blockchain.</td>
<td width="50%"><a href="docs/media/video/5G-Nexus-demo-3D.mp4"><img src="docs/media/demo_3d.jpg" alt="Jumeau numérique et architecture en 3D"></a><br><b>Démonstration 3D</b> (1 min 18 s) : le jumeau numérique et l'architecture 5G en relief.</td>
</tr>
</table>

**Comment lire les vidéos.** Les sous-titres en haut de l'écran expliquent chaque étape. Les cadres orange montrent où regarder ; un cadre vert signale un résultat positif, un cadre rouge un problème détecté.

**Ce qu'elles montrent, et ce qu'elles ne montrent pas.** Ce sont des enregistrements de l'application de ce dépôt (backend et interface) en mode **Démonstration** : les mesures viennent du jumeau numérique (`synthetic_demo`), comme l'indique en permanence l'en-tête. La colonne « Données » précise, pour chaque vidéo, ce qui est calculé, simulé ou illustré.

| Partie | Ce que prouve la vidéo | Données | Voir |
|---|---|---|---|
| [Vue d'ensemble](#vue-densemble) | l'état du réseau en un coup d'œil, mode Technique | jumeau (démonstration) | [animation](docs/media/gif/01_vue_ensemble.gif) · [vidéo HD](docs/media/video/01_vue_ensemble.mp4) (16 s) |
| [Jumeau numérique 2D](#jumeau-numérique--atelier-20) | antennes, terminaux et liens en direct ; fiche d'une antenne ; handover prédit | jumeau (démonstration) | [animation](docs/media/gif/03_jumeau_2d.gif) · [vidéo HD](docs/media/video/03_jumeau_2d.mp4) (30 s) |
| [Jumeau numérique 3D](#jumeau-numérique--atelier-20) | le même réseau en relief, caméra libre | jumeau (démonstration) | [animation](docs/media/gif/04_jumeau_3d.gif) · [vidéo HD](docs/media/video/04_jumeau_3d.mp4) (26 s) |
| [Architecture 5G](#architecture-5g) | procédures 5G-AKA et session PDU animées, fiche de l'AMF | procédures illustrées, statut réel / simulé affiché | [animation](docs/media/gif/05_architecture.gif) · [vidéo HD](docs/media/video/05_architecture.mp4) (24 s) |
| [Architecture 5G en 3D](#architecture-5g) | le chemin d'une session PDU dans le cœur, en relief | procédures illustrées | [animation](docs/media/gif/06_architecture_3d.gif) · [vidéo HD](docs/media/video/06_architecture_3d.mp4) (27 s) |
| [Données](#données--atelier-14) | mesures au format commun, filtres, export pour Kaggle | jeu `synthetic_demo` | [animation](docs/media/gif/07_donnees.gif) · [vidéo HD](docs/media/video/07_donnees.mp4) (9 s) |
| [Handover](#handover--atelier-24) | terminaux classés par probabilité, antenne cible, prédit / observé | modèle entraîné, données de démonstration | [animation](docs/media/gif/08_handover.gif) · [vidéo HD](docs/media/video/08_handover.mp4) (10 s) |
| [Anomalies](#anomalies--atelier-25) | score au-dessus du seuil → alerte typée | modèle entraîné, données de démonstration | [animation](docs/media/gif/09_anomalies.gif) · [vidéo HD](docs/media/video/09_anomalies.mp4) (10 s) |
| [Optimisation](#optimisation--atelier-26) | prévision à 30 s, répartition proposée, gain simulé | modèle entraîné, effet simulé | [animation](docs/media/gif/10_optimisation.gif) · [vidéo HD](docs/media/video/10_optimisation.mp4) (10 s) |
| [IA générative](#ia-générative--atelier-23) | génération puis validation statistique | copule gaussienne, test KS | [animation](docs/media/gif/11_ia_generative.gif) · [vidéo HD](docs/media/video/11_ia_generative.mp4) (10 s) |
| [Security Center : attaque](#security-center--atelier-27) | référence → attaque → détection → protection proposée | attaque simulée, laboratoire isolé | [animation](docs/media/gif/12_security_attaque.gif) · [vidéo HD](docs/media/video/12_security_attaque.mp4) (26 s) |
| [Security Center : protection](#security-center--atelier-27) | confirmation → retour à la normale → bilan avant / après | attaque simulée, laboratoire isolé | [animation](docs/media/gif/13_security_protection.gif) · [vidéo HD](docs/media/video/13_security_protection.mp4) (31 s) |
| [Blockchain](#blockchain--atelier-21) | vérification intègre, puis falsification détectée | registre local SHA-256, calcul réel | [animation](docs/media/gif/14_blockchain.gif) · [vidéo HD](docs/media/video/14_blockchain.mp4) (19 s) |
| [Integration Lab](#integration-lab--atelier-28) | les 15 étapes, du terminal à la preuve | mixte : source affichée à chaque étape | [animation](docs/media/gif/15_integration_lab.gif) · [vidéo HD](docs/media/video/15_integration_lab.mp4) (34 s) |
| [Déploiement et Edge](#déploiement--ateliers-9-à-12) | où tourne chaque composant, Edge contre central | modèle Edge simulé | [animation](docs/media/gif/16_deploiement_edge.gif) · [vidéo HD](docs/media/video/16_deploiement_edge.mp4) (10 s) |
| [Quantique](#quantique--atelier-22) | 4 solveurs sur le même problème d'allocation | QAOA simulé sur processeur classique | [animation](docs/media/gif/17_quantique.gif) · [vidéo HD](docs/media/video/17_quantique.mp4) (10 s) |
| [Dictionnaire](#pour-apprendre-et-régler) | chaque métrique expliquée simplement | — | [animation](docs/media/gif/02_dictionnaire.gif) · [vidéo HD](docs/media/video/02_dictionnaire.mp4) (6 s) |

---

## 3. Architecture : comment tout s'enchaîne

```mermaid
flowchart LR
    subgraph LAB["Laboratoire 5G · VMware Workstation"]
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

## 4. Visite guidée de l'interface

Pour chaque page : l'**enjeu métier** auquel elle répond, la **vidéo** de la page en fonctionnement, puis ce que la vidéo **prouve**. Les captures fixes restent disponibles sous chaque vidéo.

### Superviser

#### Vue d'ensemble

> **Enjeu métier.** Avant toute analyse, l'opératrice doit savoir en quelques secondes si le réseau va bien : combien de terminaux sont actifs, quelle latence ils subissent, quel débit circule, combien d'alertes attendent une réponse.

<p align="center">
  <a href="docs/media/video/01_vue_ensemble.mp4"><img src="docs/media/gif/01_vue_ensemble.gif" width="860" alt="Vue d'ensemble en fonctionnement"></a>
  <br><sub>▶ Animation accélérée · cliquer pour la vidéo HD (16 s)</sub>
</p>

**Ce que prouve la vidéo**

* les quatre indicateurs clés et le jumeau compact se mettent à jour chaque seconde ;
* les événements récents (handovers, anomalies) défilent en direct ;
* le mode **Technique** ajoute, sur le même écran, les protocoles, adresses et règles utiles à l'ingénieur.

<details>
<summary>Capture d'écran fixe</summary>

![Vue d'ensemble de 5G Nexus](docs/screenshots/readme/01_vue_ensemble.png)

</details>

#### Jumeau numérique · atelier 20

> **Enjeu métier.** On ne teste pas une panne ou une surcharge sur un réseau en service. Le jumeau numérique donne une image fidèle et vivante du réseau, sur laquelle on peut observer, comprendre et essayer des scénarios sans risque pour les abonnés.

Une copie virtuelle du réseau, mise à jour chaque seconde. Les couleurs du sol indiquent la charge des antennes ; un arc violet montre un handover réel, des pointillés orange un handover prédit par l'IA ; un anneau orange ou rouge signale une anomalie. On peut cliquer sur une antenne, un terminal ou le cœur, filtrer par slice, injecter une panne ou changer la charge.

<p align="center">
  <a href="docs/media/video/03_jumeau_2d.mp4"><img src="docs/media/gif/03_jumeau_2d.gif" width="860" alt="Jumeau numérique 2D en fonctionnement"></a>
  <br><sub>▶ Animation accélérée · cliquer pour la vidéo HD (30 s)</sub>
</p>

**Ce que prouve la vidéo**

* antennes, terminaux colorés par slice et liens radio évoluent en direct ;
* un clic sur une antenne ouvre sa charge et la liste de ses terminaux ;
* sur un terminal, l'IA affiche la probabilité qu'il change d'antenne dans les 5 prochaines secondes, puis le lien vers son chemin dans l'architecture 5G.

**Le même jumeau en 3D**

<p align="center">
  <a href="docs/media/video/04_jumeau_3d.mp4"><img src="docs/media/gif/04_jumeau_3d.gif" width="760" alt="Jumeau numérique 3D en fonctionnement"></a>
  <br><sub>▶ Animation accélérée · cliquer pour la vidéo HD (26 s)</sub>
</p>

<details>
<summary>Capture d'écran fixe</summary>

![Jumeau numérique](docs/screenshots/readme/02_jumeau.png)

</details>

<details>
<summary>Fonctionnement du jumeau</summary>

* **Données venant uniquement du backend** : `GET /api/network/topology`, `/api/network/gnbs`, `/ues`, `/links`, `/events`, `POST /api/network/nodes/{id}/state` (maintenance) et le flux `WebSocket /ws/live`. Aucune position n'est inventée par le navigateur.
* **Démonstration** : topologie simulée (3 gNB). **Réseau réel** : topologie du laboratoire (`data/topology_lab_real.json`) ; les gNB vus dans les mesures sont ajoutés automatiquement ; les terminaux sont placés de façon schématique autour de leur gNB, car UERANSIM ne fournit pas de position (c'est indiqué dans l'inspecteur).
* **3D ou 2D** : la 3D passe seule en vue 2D si WebGL est absent ou échoue, et s'allège si un rendu logiciel est détecté (VirtualBox sans accélération). `/twin?view=2d` force la vue légère.
* **Liens** : une alerte ou une prédiction ouvre le jumeau sur le terminal (`/twin?select=ue-007`) ; depuis un terminal, on ouvre son chemin dans l'architecture 5G.
</details>

#### Architecture 5G

> **Enjeu métier.** Quand un service se dégrade, il faut savoir quelle fonction du cœur est en cause. Cette page rend lisible ce qui se passe à l'intérieur du cœur 5G, procédure par procédure, pour diagnostiquer vite et expliquer simplement.

Comment le cœur 5G fonctionne de l'intérieur : AMF, SMF, UPF, AUSF, UDM, UDR, NRF, PCF, NSSF. Huit procédures sont animées pas à pas (enregistrement, authentification, session PDU, SMF ↔ UPF, données, handover, slicing, sécurité). Les couleurs distinguent ce qui est **réel et vérifié**, **réel non vérifié**, **simulé** ou **illustratif**. Aucune adresse ni aucun port n'est inventé.

<p align="center">
  <a href="docs/media/video/05_architecture.mp4"><img src="docs/media/gif/05_architecture.gif" width="860" alt="Architecture 5G : procédures animées"></a>
  <br><sub>▶ Animation accélérée · cliquer pour la vidéo HD (24 s)</sub>
</p>

**Ce que prouve la vidéo**

* le chemin des données d'un terminal : UE → gNB → UPF → pare-feu → Internet ;
* l'authentification 5G-AKA animée pas à pas entre AMF, AUSF et UDM ;
* la fiche de l'AMF : rôle, machine, adresse, et des ports marqués « non vérifiés » tant que le collecteur n'a pas lu la configuration.

**La session PDU en 3D**

<p align="center">
  <a href="docs/media/video/06_architecture_3d.mp4"><img src="docs/media/gif/06_architecture_3d.gif" width="760" alt="Architecture 5G en 3D : session PDU"></a>
  <br><sub>▶ Animation accélérée · cliquer pour la vidéo HD (27 s)</sub>
</p>

<details>
<summary>Capture d'écran fixe</summary>

![Architecture 5G : chemin des données d'un terminal](docs/screenshots/readme/03_architecture.png)

</details>

#### Données · atelier 14

> **Enjeu métier.** Une IA ne vaut que par ses données. Mesures simulées, jeux Kaggle ou mesures réelles du laboratoire arrivent toutes au même format, contrôlées colonne par colonne, prêtes à entraîner les modèles.

Toutes les mesures au même format : filtres par slice et par terminal, graphiques, qualité de chaque colonne, export CSV pour Kaggle.

<p align="center">
  <a href="docs/media/video/07_donnees.mp4"><img src="docs/media/gif/07_donnees.gif" width="860" alt="Page Données en fonctionnement"></a>
  <br><sub>▶ Animation accélérée · cliquer pour la vidéo HD (9 s)</sub>
</p>

**Ce que prouve la vidéo**

* les mesures arrivent au format commun de 28 colonnes ;
* filtres par slice et par terminal, graphiques de latence et de débit ;
* l'export CSV prépare l'entraînement sur Kaggle.

<details>
<summary>Capture d'écran fixe</summary>

![Données](docs/screenshots/readme/04_donnees.png)

</details>

### Comprendre avec l'IA

#### Handover · atelier 24

> **Enjeu métier.** Un changement d'antenne raté, c'est un appel coupé ou une vidéo figée. Prévoir le handover 5 secondes à l'avance laisse le temps de préparer l'antenne cible, au lieu de réagir quand le signal est déjà dégradé.

Quel terminal va changer d'antenne dans les 5 prochaines secondes, et vers laquelle. Le graphique superpose la probabilité prédite et les changements réellement observés.

<p align="center">
  <a href="docs/media/video/08_handover.mp4"><img src="docs/media/gif/08_handover.gif" width="860" alt="Prédiction de handover en fonctionnement"></a>
  <br><sub>▶ Animation accélérée · cliquer pour la vidéo HD (10 s)</sub>
</p>

**Ce que prouve la vidéo**

* les terminaux sont classés par probabilité de handover, avec l'antenne cible prévue ;
* la courbe de probabilité prédite se superpose aux changements réellement observés ;
* les métriques du modèle (F1, ROC-AUC) viennent du fichier produit à l'entraînement.

<details>
<summary>Capture d'écran fixe</summary>

![Prédiction de handover](docs/screenshots/readme/05_handover.png)

</details>

#### Anomalies · atelier 25

> **Enjeu métier.** Des milliers de mesures arrivent chaque minute : impossible de les surveiller à l'œil. L'IA trie, signale les comportements suspects et propose leur type ; l'opératrice garde la décision.

L'IA repère les mesures inhabituelles et propose leur type. Une alerte est une **suspicion**, jamais une attaque confirmée. Chaque alerte se suit (nouvelle, en analyse, résolue) et possède sa preuve dans la blockchain.

<p align="center">
  <a href="docs/media/video/09_anomalies.mp4"><img src="docs/media/gif/09_anomalies.gif" width="860" alt="Détection d'anomalies en fonctionnement"></a>
  <br><sub>▶ Animation accélérée · cliquer pour la vidéo HD (10 s)</sub>
</p>

**Ce que prouve la vidéo**

* chaque mesure reçoit un score d'anomalie ; au-dessus du seuil, une alerte est levée ;
* l'alerte est typée et suivie (nouvelle, en analyse, résolue) ;
* une alerte reste une **suspicion**, jamais une attaque confirmée.

<details>
<summary>Capture d'écran fixe</summary>

![Détection d'anomalies](docs/screenshots/readme/06_anomalies.png)

</details>

#### Optimisation · atelier 26

> **Enjeu métier.** La capacité est limitée et chaque slice a ses exigences. Sur-dimensionner coûte cher, sous-dimensionner dégrade le service : il faut répartir la capacité selon la demande à venir, pas celle d'hier.

L'IA prévoit la demande des 30 prochaines secondes et propose une répartition de la capacité entre les slices. On simule d'abord l'effet ; rien n'est appliqué sans confirmation.

<p align="center">
  <a href="docs/media/video/10_optimisation.mp4"><img src="docs/media/gif/10_optimisation.gif" width="860" alt="Optimisation des ressources en fonctionnement"></a>
  <br><sub>▶ Animation accélérée · cliquer pour la vidéo HD (10 s)</sub>
</p>

**Ce que prouve la vidéo**

* l'IA prévoit la demande de chaque slice à 30 secondes ;
* elle propose une répartition de la capacité entre les slices ;
* l'effet est **simulé avant** toute application : rien ne change sans confirmation.

<details>
<summary>Capture d'écran fixe</summary>

![Optimisation des ressources](docs/screenshots/readme/07_optimisation.png)

</details>

#### IA générative · atelier 23

> **Enjeu métier.** Les situations rares (pannes, attaques, pics de charge) manquent dans les données réelles. Générer des données réalistes permet d'entraîner et de tester les modèles sur ces cas, sans attendre qu'ils se produisent.

Génère des mesures, des profils de terminaux, du trafic ou des configurations de slices, puis vérifie qu'ils ressemblent aux vraies données (test KS, corrélations).

<p align="center">
  <a href="docs/media/video/11_ia_generative.mp4"><img src="docs/media/gif/11_ia_generative.gif" width="860" alt="IA générative en fonctionnement"></a>
  <br><sub>▶ Animation accélérée · cliquer pour la vidéo HD (10 s)</sub>
</p>

**Ce que prouve la vidéo**

* les mesures générées sont produites à la demande ;
* leur ressemblance avec les vraies données est **validée statistiquement** (test KS, corrélations) ;
* les configurations de slices générées sont validées, jamais appliquées automatiquement.

<details>
<summary>Capture d'écran fixe</summary>

![IA générative](docs/screenshots/readme/08_ia_generative.png)

</details>

### Laboratoires

#### Security Center · atelier 27

> **Enjeu métier.** Il faut savoir si l'on détecte et si l'on contient une attaque **avant** qu'elle ne survienne en production. Le Security Center rejoue des attaques contrôlées, dans un laboratoire isolé, et mesure l'effet de chaque protection.

Un laboratoire d'attaques **contrôlées et simulées** : DoS, usurpation d'adresse IP, terminal non autorisé. Le déroulé est toujours le même : référence → attaque → détection → protection proposée → confirmation → résultat.

<table>
<tr>
<td width="50%"><a href="docs/media/video/12_security_attaque.mp4"><img src="docs/media/gif/12_security_attaque.gif" alt="DoS contrôlé : attaque puis détection"></a><br><b>Attaque → détection</b> : trois terminaux de test inondent l'UPF ; l'IA signale une suspicion de DoS et propose une protection.<br><sub>▶ vidéo HD (26 s)</sub></td>
<td width="50%"><a href="docs/media/video/13_security_protection.mp4"><img src="docs/media/gif/13_security_protection.gif" alt="Protection confirmée puis résultat"></a><br><b>Protection → résultat</b> : l'opératrice confirme, le flot est bloqué, les mesures reviennent près de la référence.<br><sub>▶ vidéo HD (31 s)</sub></td>
</tr>
</table>

**Ce que prouvent les vidéos**

* le déroulé complet, toujours identique : référence → attaque → détection → protection proposée → confirmation → résultat ;
* latence, pertes et charge de l'UPF passent au rouge pendant l'attaque, puis reviennent près de la référence ;
* aucune protection n'est appliquée sans la confirmation de l'opératrice.

<details>
<summary>Captures d'écran fixes</summary>

<table>
<tr>
<td width="50%"><img src="docs/screenshots/readme/09_security_attaque.png" alt="Attaque DoS en cours"><br><b>Pendant l'attaque</b> : les paquets rouges saturent l'UPF, la latence et les pertes explosent.</td>
<td width="50%"><img src="docs/screenshots/readme/10_security_resultat.png" alt="Résultat de la protection"><br><b>Après la protection</b> : les barres vertes reviennent près de la référence grise.</td>
</tr>
</table>

</details>

Détecter n'est pas protéger : l'IA alerte, le **firewall** et les **ACL** bloquent. Les règles se modifient, se testent sur un paquet et s'annulent en un clic ; elles s'exportent vers nftables pour la VM, sans jamais être appliquées seules par le backend.

![Règles du firewall](docs/screenshots/readme/11_security_regles.png)

#### Blockchain · atelier 21

> **Enjeu métier.** Après un incident, il faut pouvoir prouver qui a décidé quoi, et quand, sans que personne ne puisse réécrire l'historique. C'est une exigence d'audit et de confiance entre les équipes.

Seule l'**empreinte SHA-256** d'un événement est scellée ; son contenu reste à part. Vérifier = recalculer l'empreinte et la comparer.

<p align="center">
  <a href="docs/media/video/14_blockchain.mp4"><img src="docs/media/gif/14_blockchain.gif" width="860" alt="Blockchain : vérification puis falsification détectée"></a>
  <br><sub>▶ Animation accélérée · cliquer pour la vidéo HD (19 s)</sub>
</p>

**Ce que prouve la vidéo**

* un événement suit le pipeline de preuve : empreinte SHA-256, transaction, bloc, vérification ;
* la vérification recalcule l'empreinte et conclut « intègre » ;
* en modifiant **une seule valeur** du contenu, l'empreinte ne correspond plus : la falsification est détectée.

<details>
<summary>Captures d'écran fixes</summary>

<table>
<tr>
<td width="50%"><img src="docs/screenshots/readme/12_blockchain_integre.png" alt="Vérification intègre"><br><b>Intègre</b> : le contenu correspond à l'empreinte scellée.</td>
<td width="50%"><img src="docs/screenshots/readme/13_blockchain_falsification.png" alt="Falsification détectée"><br><b>Falsification détectée</b> : une seule valeur modifiée suffit.</td>
</tr>
</table>

</details>

Deux niveaux : un registre local (partout) et **Hyperledger Fabric 2.5** à deux organisations sur la VM Ubuntu. Quatre verdicts possibles : intègre, falsification détectée, transaction en attente, Fabric indisponible.

![Réseau Hyperledger Fabric](docs/screenshots/readme/14_blockchain_fabric.png)

#### Integration Lab · atelier 28

> **Enjeu métier.** Des briques qui fonctionnent séparément ne font pas un système. L'Integration Lab montre qu'elles s'enchaînent sur un même scénario, du terminal jusqu'à la preuve, et indique honnêtement la source de chaque étape.

Le scénario complet en 15 étapes : un terminal se connecte, s'authentifie, ouvre une session, reçoit une slice ; le trafic est mesuré ; l'IA analyse et prédit ; une attaque est simulée puis détectée ; l'opératrice confirme la protection ; la décision est scellée puis vérifiée. Chaque étape indique sa source : **réel**, **jumeau**, **simulé** ou **opérateur**.

<p align="center">
  <a href="docs/media/video/15_integration_lab.mp4"><img src="docs/media/gif/15_integration_lab.gif" width="860" alt="Integration Lab : scénario intégré"></a>
  <br><sub>▶ Animation accélérée · cliquer pour la vidéo HD (34 s)</sub>
</p>

**Ce que prouve la vidéo**

* les 15 étapes s'enchaînent jusqu'à « 15 étapes sur 15 » ;
* chaque étape porte sa source : **réel**, **jumeau**, **simulé** ou **opérateur** ;
* la décision finale est vérifiée dans le registre : « intègre ».

<details>
<summary>Capture d'écran fixe</summary>

![Integration Lab](docs/screenshots/readme/15_integration_lab.png)

</details>

#### Déploiement · ateliers 9 à 12

> **Enjeu métier.** Pour décider où placer un service, il faut savoir où tourne chaque composant et ce que l'on gagne à le rapprocher des utilisateurs : l'Edge réduit le temps de réponse et le trafic vers le cœur.

Où tourne chaque composant (application, cœur 5G, Fabric, Edge), les conteneurs Docker, et la comparaison entre un traitement **Edge** (près de l'antenne) et un traitement **central**.

<p align="center">
  <a href="docs/media/video/16_deploiement_edge.mp4"><img src="docs/media/gif/16_deploiement_edge.gif" width="860" alt="Déploiement et Edge"></a>
  <br><sub>▶ Animation accélérée · cliquer pour la vidéo HD (10 s)</sub>
</p>

**Ce que prouve la vidéo**

* le chemin du cloud jusqu'à l'antenne, composant par composant ;
* la comparaison Edge / central en fonction de la charge (modèle simulé) ;
* le panneau des conteneurs interroge le vrai démon Docker : sur la machine d'enregistrement, sans Docker, il le signale au lieu d'inventer un état.

<details>
<summary>Capture d'écran fixe</summary>

![Déploiement, Docker et Edge](docs/screenshots/readme/16_deploiement.png)

</details>

#### Quantique · atelier 22

> **Enjeu métier.** Quand le réseau grandit, répartir les ressources devient un problème combinatoire. On évalue dès maintenant une approche quantique, à côté des méthodes classiques, sur le même problème.

Le même problème d'allocation résolu par quatre méthodes, dont un algorithme quantique (QAOA) simulé sur processeur classique.

<p align="center">
  <a href="docs/media/video/17_quantique.mp4"><img src="docs/media/gif/17_quantique.gif" width="860" alt="Optimisation quantique"></a>
  <br><sub>▶ Animation accélérée · cliquer pour la vidéo HD (10 s)</sub>
</p>

**Ce que prouve la vidéo**

* le même problème d'allocation est résolu par quatre méthodes ;
* le QAOA, **simulé sur processeur classique**, atteint le même optimum que la recherche exhaustive.

<details>
<summary>Capture d'écran fixe</summary>

![Optimisation quantique](docs/screenshots/readme/17_quantique.png)

</details>

### Pour apprendre et régler

| Mode Débutant / Technique et dictionnaire | Paramètres |
|---|---|
| ![Dictionnaire des métriques](docs/screenshots/readme/19_dictionnaire.png) | ![Paramètres](docs/screenshots/readme/18_parametres.png) |
| **Débutant** affiche l'objectif de chaque page ; **Technique** montre protocoles, adresses et règles. Le **Dictionnaire** explique chaque métrique (latence, RSRP, F1, MAE…). | Source de données, état des modèles, test sur les mesures réelles, recalibrage, connexions. |

L'interface s'adapte au téléphone (menu latéral en tiroir).

<p align="center">
  <a href="docs/media/video/02_dictionnaire.mp4"><img src="docs/media/gif/02_dictionnaire.gif" width="760" alt="Dictionnaire des métriques"></a>
  <br><sub>▶ Animation accélérée · cliquer pour la vidéo HD (6 s)</sub>
</p>


---

## 5. L'intelligence artificielle en détail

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

## 6. Démarrer sur Windows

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

## 7. Entraîner les modèles sur Kaggle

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

## 8. Passer aux mesures réelles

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

## 9. Déployer sur la VM Ubuntu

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

## 10. Blockchain, sécurité, Edge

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

## 11. Tests

```powershell
cd backend
.\.venv\Scripts\python tests\test_core.py    # 9 tests : simulateur, schéma, fuites, optimiseur, quantique, génératif, registre
.\.venv\Scripts\python tests\test_v3.py      # 9 tests : firewall, ACL, scénarios, IA, Fabric, architecture, intégration
cd ..\blockchain\chaincode\nexus-events
node test\mock_test.js                        # logique du chaincode, sans réseau Fabric
```

Ce qui a été exécuté et ce qui reste à prouver sur le laboratoire : [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md).

---

## 12. Réel, simulé ou illustratif ? Garde-fous

| Élément | Statut |
|---|---|
| Latence, gigue, débit, pertes en mode réseau réel | **mesurés** sur l'interface du terminal |
| RSRP et SINR en mode réel | **estimés** par le jumeau (UERANSIM ne simule pas la radio) |
| Attaques du Security Center | **simulées** dans un laboratoire isolé ; procédures réelles fournies |
| Hyperledger Fabric | **réel** une fois déployé ; sinon l'interface affiche « Fabric indisponible » |
| QAOA | **simulé** sur processeur classique |
| Kubernetes | le cœur Open5GS de l'équipe est orchestré sur **k3s** (partie A du projet) ; l'application 5G Nexus elle-même n'est **pas** déployée sur Kubernetes |
| O-RAN | **non déployé**, présenté comme tel |
| Vidéos de ce README | enregistrements de l'application en mode **Démonstration** ; sous-titres et cadres ajoutés pour guider la lecture |

Garde-fous appliqués dans l'application :

* les données synthétiques portent toujours la source `synthetic_demo`, affichée en permanence ;
* une anomalie n'est jamais présentée comme une attaque confirmée ;
* aucune action sur le réseau sans simulation préalable et confirmation (optimisation, règles de sécurité) ; les règles réelles passent par un script nftables à relire, avec retour arrière ;
* les configurations de slices générées sont validées mais jamais appliquées automatiquement ;
* chaque décision sensible est scellée dans la blockchain avec son auteur.

---

## 13. Limites

* UERANSIM ne simule pas de canal radio : RSRP / SINR des terminaux réels sont estimés et leur position est schématique.
* Les modèles entraînés sur données synthétiques dérivent sur le réel : on mesure la dérive (KS), puis on recalibre ou ré-entraîne.
* Le jumeau est un modèle simplifié (pas de simulation paquet par paquet) ; ses écarts avec Open5GS sont quantifiés.
* QAOA est limité à environ 16 qubits en simulation.
* La 3D demande WebGL ; sinon la vue 2D prend le relais.
* Hyperledger Fabric doit tourner sur la même VM que le backend.

---

## 14. Documentation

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
| [docs/media/](docs/media/) | démonstrations : animations GIF (`gif/`) et vidéos HD (`video/`) |
| [AUDIT_COMPLET_5G.md](docs/AUDIT_COMPLET_5G.md) | audit avant la version 3 |

Maquette et design system (couleurs, typographie IBM Plex Sans) : [fichier Figma](https://www.figma.com/design/0L2TpCDx3t036yZy7c0yDQ).

---

Projet fédérateur 5G · Institut Supérieur d'Informatique (ISI), Tunis · 2026
