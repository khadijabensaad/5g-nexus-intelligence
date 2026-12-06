# Feuille de route v3

Ordre retenu : d'abord les preuves (Fabric, sécurité), ensuite la pédagogie (architecture), enfin l'intégration.

| Phase | Contenu | Où | Preuve attendue |
|---|---|---|---|
| 1 | Audit | `docs/AUDIT_COMPLET_5G.md` | Tests v2 relancés |
| 2 | Corrections | `services/ledger.py` : ancrage Fabric hors boucle temps réel | Test unitaire de la file d'attente |
| 3 | Atelier 21 | `deploy/fabric/`, `services/fabric.py`, page Blockchain | `fabric_proof.sh` : transaction + requête enregistrées dans `docs/proofs/fabric/` |
| 4 | Atelier 27 | `nexus_core/security_lab.py`, `services/security.py`, page Security Center, `deploy/security/` | Tests unitaires firewall / ACL / scénarios ; avant/après |
| 5 | Architecture 3D | `services/architecture.py`, page Architecture 5G | Capture 2D ; 3D testée dans un navigateur WebGL |
| 6 | Docker / Edge | `services/infra.py`, `deploy/edge/`, page Déploiement | Inventaire Docker sur la VM ; RTT Edge vs central |
| 7 | Atelier 28 | `services/integration.py`, page Integration Lab | Déroulé des 15 étapes |
| 8 | Tests et docs | `backend/tests/`, `docs/` | `docs/TEST_RESULTS.md`, captures, conformité 28 ateliers |

## À faire sur le laboratoire (ne peut pas être fait depuis l'environnement de développement)

1. VM Ubuntu : `bash deploy/fabric/setup_fabric.sh` puis `bash deploy/fabric/fabric_proof.sh`.
2. VM1 : `python3 nexus_collector.py --mode core` (inventaire des NF et logs de sécurité).
3. Avec l'étudiant B : DoS contrôlé (`deploy/security/dos_controlled.sh`) et UE non autorisé (`deploy/security/ue-unauthorized.yaml`).
4. VM2 : service Edge (`deploy/edge/edge_service.py`) et `edge_target` dans le collecteur.
5. Ouvrir la page Architecture 5G en 3D dans le navigateur et faire une capture.
