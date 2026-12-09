# Guide — Docker, Cloud et Edge

## 1. Deux déploiements distincts

| Ce qui est déployé | Comment | Fichier |
|---|---|---|
| Application 5G Nexus (backend + interface) | Docker Compose **ou** systemd | `docker-compose.yml`, `deploy/ubuntu/install.sh` |
| Réseau 5G (Open5GS, MongoDB, UERANSIM) | VM1 et VM2, paquets + systemd | équipe (étudiants A et B) |
| Hyperledger Fabric | conteneurs du test-network | `deploy/fabric/setup_fabric.sh` |
| Service Edge | conteneur ou processus Python | `deploy/edge/` |

Lancer `docker compose up` ne conteneurise **pas** le réseau 5G. Open5GS et UERANSIM restent en VM : l'UPF utilise l'interface TUN `ogstun` et le routage de la VM, UERANSIM crée `uesimtun0`. Les conteneuriser est possible (images communautaires, mode privilégié) mais casserait la configuration actuelle du laboratoire ; c'est une étude, pas un prérequis.

La page **Déploiement** affiche le plan complet (où, comment, pourquoi, responsable).

## 2. Docker

```bash
# Application 5G Nexus (VM Ubuntu)
docker compose up -d --build        # http://<IP-VM>:8000
docker compose logs -f nexus
# Service Edge (VM2, près du gNB)
docker compose -f deploy/edge/compose.edge.yml up -d
# Service central (VM1 ou autre machine)
EDGE_NAME=central docker compose -f deploy/edge/compose.edge.yml up -d
```

Page Déploiement → Conteneurs : nom, image, état, ports, CPU, mémoire, logs (lus par `docker ps`, `docker stats`, `docker logs` sur la machine du backend). Si le démon Docker ne répond pas, la page l'indique avec la raison.

## 3. Expérience Edge vs central (atelier 12)

Mesure réelle :

1. VM2 : service Edge sur le port 8090. VM1 (ou machine distante) : service central.
2. `collector_config.json` de VM2 : `"edge_target": "<IP du service Edge>"`, `"central_target": "<IP du service central>"`.
3. Le collecteur mesure le RTT vers les deux depuis `uesimtunX`, au même instant (`edge_rtt_ms`, `central_rtt_ms`).
4. Page Déploiement : moyennes, p95, nombre de mesures et courbe.

Modèle comparatif (étiqueté « modèle simulé ») : temps de réponse = aller-retour réseau + attente M/M/1 + traitement, en fonction de la charge. Hypothèses modifiables (latence WAN, temps de traitement, capacité). Il montre aussi le trafic évité vers le cloud.

## 4. Plusieurs UE et plusieurs utilisateurs

* Plusieurs **UE** : une entrée par UE dans `collector_config.json` (`ues`), ou détection automatique des `uesimtun*`.
* Plusieurs **utilisateurs de l'interface** : non géré dans cette version (pas d'authentification ni de rôles). Les décisions sensibles (mitigation, règles, optimisation) sont tracées dans le registre blockchain avec leur auteur. À ajouter si l'application est exposée hors du réseau du laboratoire.

## 5. Kubernetes et O-RAN

Non déployés dans ce laboratoire (périmètre de l'étudiant A). Ils apparaissent comme « non déployé » dans l'architecture.
