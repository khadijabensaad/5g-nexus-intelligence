# Fonctionnalités manquantes (état v2)

Priorité : P1 bloquant pour le jury · P2 important · P3 souhaitable. La colonne « v3 » indique ce qui est traité dans cette version.

| # | Fonctionnalité | Atelier | Priorité | v3 |
|---|---|---|---|---|
| 1 | Réseau Fabric 2.5 à 2 organisations, canal dédié, politique d'endossement explicite | 21 | P1 | Scripts + preuve à exécuter sur la VM |
| 2 | Ancrage Fabric asynchrone (file d'attente), états EN ATTENTE / INDISPONIBLE | 21 | P1 | Oui |
| 3 | Visualisation organisations, peers, orderer, canal, chaincode et leur état | 21 | P1 | Oui |
| 4 | Test Fabric « transaction + requête » depuis l'interface, résultat enregistré | 21 | P1 | Oui (s'exécute quand Fabric tourne) |
| 5 | Pipeline pédagogique Événement → SHA-256 → Transaction → Bloc → Vérification | 21 | P1 | Oui |
| 6 | Comparaison registre local / Fabric | 21 | P2 | Oui |
| 7 | Scénarios DoS, spoofing, UE non autorisé avec conditions, logs, conséquences | 27 | P1 | Oui (laboratoire simulé + procédure réelle DoS / UE non autorisé) |
| 8 | Firewall à règles explicites, configurables, testables, réversibles | 27 | P1 | Oui |
| 9 | ACL abonnés et flux autorisés par slice | 27 | P1 | Oui |
| 10 | Classification IA en 7 catégories, jamais « attaque confirmée » | 27 | P1 | Oui |
| 11 | Avant / après mitigation (latence, débit, pertes, CPU, alertes, trafic suspect) | 27 | P1 | Oui |
| 12 | Liaison Security Center → événement → Blockchain | 27, 21 | P1 | Oui |
| 13 | Export des règles vers nftables avec script de retour arrière | 27 | P2 | Oui |
| 14 | Détection des rejets d'authentification dans les logs AMF/UDR | 27 | P2 | Oui (collecteur) |
| 15 | Page Architecture 5G SA 3D indépendante, 2D de secours | 28 | P1 | Oui |
| 16 | État réel des NF lu sur la VM (systemd + fichiers YAML) | 28 | P1 | Oui (collecteur `--mode core`) |
| 17 | Flux animés : enregistrement, authentification, session, N4, données, handover | 28 | P1 | Oui |
| 18 | Liens Jumeau ↔ Architecture | 20 | P2 | Oui |
| 19 | Déploiement : séparer application NEXUS et réseau 5G ; inventaire Docker | 9–11 | P2 | Oui (inventaire + Compose Edge) |
| 20 | Expérience Edge vs traitement central | 12 | P2 | Oui (service Edge + mesure collecteur, simulation étiquetée) |
| 21 | Integration Lab : 15 étapes avec résultat et source de chaque étape | 28 | P1 | Oui |
| 22 | Mode Débutant / Technique, dictionnaire des métriques | Tous | P2 | Oui |
| 23 | Authentification et rôles administrateur / opérateur / observateur | 28 | P3 | Non (traçabilité des actions conservée dans le registre) |
| 24 | Kubernetes | 11 | P3 | Non (périmètre étudiant A) |
| 25 | O-RAN CU/DU | 13 | P3 | Non (présenté comme illustratif dans l'architecture) |
| 26 | Isolation des slices prouvée dans Open5GS | 6 | P2 | Non (étudiant B) — la plateforme affiche le SST mesuré |
