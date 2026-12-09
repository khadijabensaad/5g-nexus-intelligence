# Résultats des tests — v3 (06/12/2026)

Environnement d'exécution : Linux, Python 3, Node 22, Chromium (Playwright). Tous les résultats ci-dessous ont été **réellement exécutés**. Ce qui n'a pas pu l'être est listé à la fin.

## 1. Backend

| Suite | Commande | Résultat |
|---|---|---|
| Cœur v2 (simulateur, schéma, fuites, optimiseur, quantique, génératif, registre, topologie) | `python tests/test_core.py` | 9 / 9 OK |
| v3 (firewall, ACL, anti-usurpation, nftables, 7 catégories IA, 3 scénarios, service sécurité + IA + registre + retour arrière, verdicts Fabric, passerelle Fabric indisponible, architecture, Integration Lab) | `python tests/test_v3.py` | 9 / 9 OK |
| Chaincode `nexusevents` (bouchon, sans réseau) : écriture, immuabilité, refus d'un hash invalide, lot sans écrasement, vérification | `node blockchain/chaincode/nexus-events/test/mock_test.js` | 6 contrôles OK |
| Collecteur : lecture YAML Open5GS (formats 2.6 et 2.7), détection « Registration reject » | script de contrôle | OK |
| Service Edge : `/ping`, `/work?ms=5` | `python3 deploy/edge/edge_service.py` + curl | OK (5,0 ms de traitement) |
| Scripts bash (`setup_fabric.sh`, `fabric_proof.sh`, `dos_controlled.sh`) | `bash -n` | syntaxe OK (non exécutés : voir §4) |

Laboratoire de sécurité avec les modèles IA réels (moyennes, 25 dernières secondes de chaque phase, simulation) :

| Scénario | Détection | Latence (ms) avant → après | Pertes (%) avant → après | CPU (%) avant → après | Trafic suspect avant → après |
|---|---|---|---|---|---|
| DoS contrôlé | Suspicion de DoS + Surcharge UPF | 132 → 23 | 59,6 → 0,05 | 99,8 → 45,9 | 428 → 9,6 Mbit/s |
| Usurpation | moniteur anti-usurpation + Perte de paquets (IA) | 36,6 → 19,5 | 3,3 → 0,05 | 64 → 27 | 60 → 0 Mbit/s |
| UE non autorisé | moniteur d'authentification | 25,8 → 26,3 (inchangé) | 0,05 → 0,05 | 79,5 → 46,2 | 6 → 0,3 req/s |

Les valeurs varient légèrement d'une exécution à l'autre (graine aléatoire).

## 2. Interface (Playwright, harnais Starlette réutilisant les vraies routes du backend)

| Parcours | Résultat |
|---|---|
| Security Center : DoS lancé → animation → détection → protection proposée → confirmation → avant/après → preuve | OK |
| Security Center : usurpation jusqu'à la proposition | OK |
| Protection : règles, test de paquet « Paquet usurpé », ACL, versions ; Journal | OK |
| Blockchain : pipeline, vérification INTÈGRE, falsification → FALSIFICATION DÉTECTÉE, restauration, Réseau Fabric, test de transaction (échec « pré-requis » attendu sans Fabric), audit | OK |
| Architecture 5G (2D) : sélection AMF, procédure Session PDU, filtre Sécurité, chemin d'un UE depuis le jumeau, connexions N2/N3 d'un gNB | OK |
| Integration Lab : 15 étapes, attente opérateur, confirmation, verdict INTÈGRE | OK |
| Déploiement : chaîne cloud → UE, modèle Edge, Docker non joignable signalé | OK |
| Dictionnaire, modes Débutant / Technique | OK |
| Mobile 390 × 844 : Security Center, Blockchain, Architecture | OK |
| Erreurs JavaScript (pageerror) | 0 |
| Erreurs console | uniquement « WebSocket handshake » : le harnais de test ne gère pas le WebSocket ; l'interface bascule sur le polling comme prévu |

Captures : `docs/screenshots/v3_*.png`.

## 3. Défauts trouvés et corrigés pendant les tests

| Défaut | Correction |
|---|---|
| `np.random.integers` dans la boucle temps réel (anomalies automatiques du jumeau) : le tick échouait à chaque tentative | `np.random.randint` (`services/hub.py`) |
| Ancrage Fabric synchrone dans la boucle temps réel | file d'attente asynchrone + lots `RecordBatch` |
| Règle de flux mMTC bloquant le trafic légitime des capteurs dans le laboratoire | flux mMTC dirigés vers le serveur IoT autorisé |
| Avant/après identiques quand une protection était déjà active | l'expérience part de la configuration de base (option « Règles actives » en mode Technique) |
| Integration Lab : résultat effacé à la fin de l'exécution | dernier résultat conservé, exécution en cours reprise au retour sur la page |
| Tableau des règles débordant sur la colonne voisine | flux regroupés (source → destination :port), mise en page pleine largeur |

## 4. Non vérifié dans cet environnement

| Élément | Pourquoi | Comment le vérifier |
|---|---|---|
| Scènes 3D (jumeau et architecture) | three.js / React Three Fiber non installables ici | `npm run dev`, pages Jumeau et Architecture 5G, bouton 3D, console F12 |
| `npm run build` | idem (Vite non installable) | `cd frontend && npm run build` |
| Hyperledger Fabric | pas de Docker ni d'Internet ici | `bash deploy/fabric/setup_fabric.sh && bash deploy/fabric/fabric_proof.sh` sur la VM |
| Collecteur sur Open5GS / UERANSIM réels, inventaire des NF | laboratoire inaccessible | `--mode core` sur VM1, `--mode ue` sur VM2 |
| DoS contrôlé et UE non autorisé réels | laboratoire inaccessible | `deploy/security/` avec l'étudiant B |
| Windows, Ubuntu 22.04 VirtualBox, Docker Compose | non disponibles ici | `GUIDE_INSTALLATION_*.md` |
