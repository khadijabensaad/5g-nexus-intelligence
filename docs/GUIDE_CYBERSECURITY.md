# Guide — Cybersécurité 5G (atelier 27)

Détecter n'est pas protéger. L'IA (atelier 25) signale un comportement atypique ; le **firewall** et les **ACL** bloquent ; la **mitigation** est réussie quand les mesures reviennent près de la référence.

## 1. Environnement isolé

* Réseau VirtualBox host-only (192.168.163.0/24), sans route vers l'extérieur pendant les essais.
* Abonnés de test uniquement (IMSI 99970…). Aucune cible externe.
* Le laboratoire du Security Center est une **simulation** (aucun paquet réel) ; les essais réels se font sur VM avec l'étudiant B.

## 2. Les trois scénarios

| | DoS / DDoS contrôlé | Usurpation d'adresse (spoofing) | UE non autorisé |
|---|---|---|---|
| Attaque | 3 UE de test envoient un flot UDP de petits paquets | un UE forge l'adresse source d'un autre abonné | un IMSI absent de l'UDM répète des enregistrements |
| Faiblesse étudiée | capacité finie de l'UPF (paquets/s) | pas de contrôle source = adresse de session | chaque tentative mobilise AMF, AUSF, UDM |
| Conditions initiales | 12 UE légitimes, UPF 800 Mbit/s et 120 kpaquets/s | ue-010 usurpe ue-003 | terminal inconnu sur le gNB-2 |
| Journaux | UPF (charge), FW (paquets limités), IA | UPF (source ≠ session), UE victime, IA | AMF (Registration Reject #3), UDM (abonné inconnu) |
| Détection | IA : Suspicion de DoS + Surcharge UPF | moniteur anti-usurpation (+ IA sur la victime) | moniteur d'authentification (l'IA métriques ne le voit pas) |
| Protection proposée | limiter chaque UE source à 2 000 paquets/s | activer l'anti-usurpation | bloquer l'IMSI (ACL) + 10 enregistrements/min |
| Réel | `deploy/security/dos_controlled.sh` | simulation uniquement | `deploy/security/ue-unauthorized.yaml` |

Déroulé dans l'interface (Security Center → Laboratoire) : référence 20 s → attaque 40 s → détection → protection proposée → **confirmation de l'opérateur** → après protection 40 s → comparaison.

L'expérience part par défaut de la configuration de base (en mode Technique : « Règles actives » pour tester vos propres règles).

## 3. Mécanismes de protection

| Mécanisme | Où | Configurable | Testable |
|---|---|---|---|
| Firewall (allow / deny / limit, première correspondance) | Protection → Firewall | ajout, désactivation, ordre, suppression | « Tester un paquet » |
| Anti-usurpation (source = adresse de session, uRPF) | Protection → ACL | interrupteur | préréglage « Paquet usurpé » |
| ACL abonnés (IMSI autorisés / bloqués) | Protection → ACL | bloquer / débloquer | préréglage « IMSI inconnu » |
| Limite d'enregistrement par IMSI | Protection → ACL | aucune, 5, 10, 30 / min | scénario UE non autorisé |
| ACL de flux par slice (ex. mMTC → serveur IoT 1883/5683) | Protection → ACL (mode Technique) | via l'API | préréglage « Capteur mMTC → web » |
| Surveillance et journaux | Journal | filtre réel / simulé | — |

Chaque modification crée une **version** ; « Restaurer » ou « Annuler » revient à une version précédente. Rien n'est appliqué au laboratoire réel par le backend.

## 4. IA : 7 catégories, jamais « attaque confirmée »

Collecte → prétraitement → Isolation Forest (score) → lissage 2 mesures sur 3 → Random Forest (type) → catégorie → alerte → proposition de mitigation.

| Catégorie | Règle |
|---|---|
| Comportement normal | score < seuil |
| Congestion | score < seuil mais charge de cellule ≥ 0,85 |
| Anomalie de latence | type `latency_spike` (ou ratio de latence ≥ 3) |
| Suspicion de DoS | type `ddos_flood` avec confiance ≥ 0,5 |
| Surcharge UPF | type `upf_overload` (ou CPU ≥ 90 %) |
| Perte de paquets | type `packet_loss_burst` (ou pertes ≥ 5 %) |
| Événement de sécurité non classifié | aucune des règles précédentes, ou moniteur à règles |

« modèle + règle » indique qu'une règle d'interprétation explicite a complété le classifieur.

## 5. Avant / après

Six mesures, moyennes sur les 25 dernières secondes de chaque phase : latence, débit, pertes, CPU du cœur, nombre d'alertes, trafic suspect. Origine affichée : « simulation (laboratoire isolé du jumeau numérique) ».

Exemple obtenu le 06/12/2026 (DoS, simulation) : latence 133 → 23 ms, pertes 59,9 → 0,05 %, CPU 100 → 48 %, trafic suspect 428 → 9,6 Mbit/s.

Sur le réseau réel : Laboratoire → « Sur le laboratoire réel » → choisir deux fenêtres horaires → comparaison calculée sur les mesures `real_5g` du collecteur.

## 6. Procédure réelle (avec l'étudiant B)

```bash
# VM1 : serveur iperf3 + collecteur (journaux AMF/UDR)
iperf3 -s -D
python3 nexus_collector.py --config collector_config.json --mode core
# VM2 : collecteur UE
python3 nexus_collector.py --config collector_config.json --mode ue
# VM2 : 1) DoS contrôlé (≤ 60 s, ≤ 200 Mbit/s, cible du laboratoire uniquement) — noter les heures
bash deploy/security/dos_controlled.sh 10.45.0.1 30
# VM2 : 2) UE non autorisé — attendre les rejets dans le Security Center → Journal (réel)
sudo nr-ue -c deploy/security/ue-unauthorized.yaml
# Protection : Security Center → Protection → Exporter nftables, relire, puis sur VM1
sudo nft -f nexus_fw.nft
# Retour arrière
sudo nft delete table inet nexus_fw
```

## 7. Liaison blockchain

Alerte de détection (`security_alert`), décision (`mitigation_applied` / `mitigation_declined`), retour arrière (`mitigation_rolled_back`) et changement de règles (`firewall_rules_changed`) sont scellés. Les boutons « Alerte enregistrée » et « Preuve blockchain » ouvrent l'événement dans l'explorateur.

## 8. Fichiers

`backend/nexus_core/security_lab.py` (moteur et scénarios), `backend/app/services/security.py`, `deploy/security/`, `frontend/src/pages/Security.jsx`, `frontend/src/security/`.
