# Guide — Blockchain et Hyperledger Fabric (atelier 21)

## 1. Deux registres, deux niveaux de preuve

| | Registre local SHA-256 | Hyperledger Fabric 2.5 |
|---|---|---|
| Où | base SQLite du backend | un registre par peer (Org1, Org2) |
| Validation | le backend | politique `AND('Org1MSP.peer','Org2MSP.peer')` + orderer Raft |
| Disponible | partout (Windows, VM) | VM Ubuntu avec Docker |
| Usage | démonstration du principe, index de l'explorateur | registre partagé, preuve opposable |

Le registre local **n'est pas** une preuve de déploiement Fabric. L'interface les affiche séparément.

Principe commun : le contenu d'un événement reste hors chaîne ; seule son empreinte SHA-256 (JSON canonique, clés triées) est inscrite. Vérifier = recalculer l'empreinte et la comparer à celle du registre.

## 2. Déployer le réseau (VM Ubuntu 22.04, Internet requis la première fois)

```bash
cd ~/5G-NEXUS
bash deploy/fabric/setup_fabric.sh
```

Le script installe Docker si besoin, télécharge fabric-samples 2.5.10 et lance :

| Composant | Adresse | MSP |
|---|---|---|
| orderer.example.com | localhost:7050 | OrdererMSP |
| peer0.org1.example.com | localhost:7051 | Org1MSP |
| peer0.org2.example.com | localhost:9051 | Org2MSP |
| ca_org1, ca_org2, ca_orderer | 7054, 8054, 9054 | identités et certificats MSP |
| canal | `nexuschannel` | |
| chaincode | `nexusevents` (JavaScript) | |

Il écrit aussi `backend/.env` (`NEXUS_BLOCKCHAIN_MODE=fabric`, canal, chaincode, politique) et journalise tout dans `docs/proofs/fabric/setup-<date>/`.

## 3. Prouver que Fabric fonctionne

```bash
bash deploy/fabric/fabric_proof.sh
```

Le script enregistre chaque commande et sa sortie dans `docs/proofs/fabric/proof-<date>/` :

1. `docker ps` (conteneurs en marche)
2. `peer lifecycle chaincode querycommitted` (approbations Org1 et Org2)
3. hauteur du canal avant
4. transaction `RecordEvent` endossée par les 2 organisations (txid)
5. requête `GetEvent` depuis Org1
6. requête `GetEvent` depuis Org2
7. `GetHistory` de la clé
8. hauteur du canal après (un bloc de plus)
9. tentative de réécriture de la même clé : **doit être refusée** (immuabilité)

Dernière ligne attendue : `RÉSULTAT : transaction enregistrée et lue par Org1 et Org2`. Joindre ce dossier au rapport.

Depuis l'interface : Blockchain → Réseau Fabric → **Tester une transaction** fait le même aller-retour et conserve le résultat.

## 4. Fonctionnement dans 5G Nexus

```bash
sudo systemctl restart nexus-backend     # relit backend/.env
```

* Chaque événement est d'abord scellé dans la chaîne locale (immédiat).
* Les événements importants (`security_*`, `mitigation_*`, `firewall_*`, `real_*`, alertes, décisions, configuration) entrent dans une **file d'attente** (`fabric_anchors`).
* Un thread envoie la file par lots de 20 avec `RecordBatch` (une transaction, ~2 s), sans jamais bloquer la boucle temps réel.
* Si Fabric ne répond pas, rien n'est marqué « ancré » : les événements restent en attente et sont renvoyés (5 essais).

États affichés par la vérification :

| État | Signification |
|---|---|
| INTÈGRE | contenu = empreinte locale = empreinte Fabric |
| FALSIFICATION DÉTECTÉE | une empreinte ne correspond plus |
| TRANSACTION EN ATTENTE | contrôle local réussi, ancrage Fabric pas encore validé |
| FABRIC INDISPONIBLE | contrôle local fait, Fabric injoignable pour la contre-vérification |

## 5. Événements 5G enregistrés

| Événement | Type | Origine |
|---|---|---|
| Enregistrement d'un UE | `real_registration_success` / `ue_registration` | logs UERANSIM/AMF (réel) ou démonstration |
| Session PDU | `real_pdu_session_established` / `pdu_session` | logs (réel) ou démonstration |
| Handover | `real_handover` / `handover` | logs ou jumeau |
| Changement de slice | `slice_change` | démonstration |
| Anomalie | `anomaly_alert` | IA (atelier 25) |
| Alerte de sécurité | `security_alert`, `real_security_auth_failure` | Security Center, logs AMF/UDR |
| Modification de configuration | `config_change`, `firewall_rules_changed` | interface |
| Mitigation | `mitigation_applied`, `mitigation_rolled_back` | Security Center |

## 6. Démonstration de falsification

Blockchain → Preuve → choisir une transaction → **Simuler une falsification** : le contenu hors chaîne est modifié, la vérification passe à FALSIFICATION DÉTECTÉE (empreinte recalculée ≠ empreinte scellée). **Restaurer** remet l'original.

## 7. Arrêt

```bash
cd ~/fabric-samples/test-network && ./network.sh down
```

## 8. Fichiers

`blockchain/chaincode/nexus-events/` (chaincode + `test/mock_test.js`), `backend/app/services/ledger.py`, `backend/app/services/fabric.py`, `deploy/fabric/`, `frontend/src/pages/Blockchain.jsx`.
