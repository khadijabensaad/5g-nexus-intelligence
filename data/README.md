# Données

* `synthetic/` — dataset **synthetic_demo** (simulé, jamais à présenter comme réel). Régénérer :
  `cd backend && python -m nexus_core.generator --out ../data/synthetic --n-ue 30 --steps 1200 --seed 7`
* `processed/` — déposer ici les datasets publics convertis au schéma commun (`source = kaggle_public`,
  ex. sortie `kaggle_public_qos_conformed.csv` du notebook A14) : visibles dans Data Explorer.
* `raw/` — logs bruts Open5GS / UERANSIM éventuels.
* Les mesures réelles (`real_5g`) sont stockées dans la base SQLite du backend et exportables depuis Settings.
Schéma : `../docs/data_dictionary.md`.
