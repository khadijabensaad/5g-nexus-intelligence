# Laboratoire de cybersécurité (atelier 27)

Règles : environnement **isolé** (réseau host-only VirtualBox), abonnés de **test**, aucune cible externe.

| Fichier | Rôle |
|---|---|
| `dos_controlled.sh` | Flot UDP iperf3 limité (≤ 60 s, ≤ 200 Mbit/s) vers une adresse du laboratoire |
| `ue-unauthorized.yaml` | UE UERANSIM avec un IMSI absent de la base : provoque des rejets d'enregistrement |
| `../../backend` → Security Center | Laboratoire simulé (DoS, usurpation, UE non autorisé), règles, avant/après |

Le scénario d'usurpation d'adresse (spoofing) est étudié **uniquement en simulation** (Security Center).

Appliquer les règles sur VM1 : Security Center → Protection → *Exporter nftables*, relire le fichier, puis
`sudo nft -f nexus_fw.nft`. Retour arrière : `sudo nft delete table inet nexus_fw`.
