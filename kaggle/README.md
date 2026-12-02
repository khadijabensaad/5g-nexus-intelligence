# Notebooks Kaggle

Importer `5G_Nexus_All_Workshops.ipynb` (un seul notebook, choisir les ateliers avec `RUN = [...]` en cellule 0 ;
environ 1 min sur CPU pour tout) ou chaque `.ipynb` individuel (Kaggle → Code → New Notebook → File → Import Notebook), **Run All**, puis
télécharger `artifacts.zip` (onglet Output) et le décompresser dans `backend/artifacts/`.

* La cellule 1 installe `nexus_core` (copie exacte du backend) : entraînement Kaggle = inférence VM.
* `DATA_SOURCE` (cellule 0) : `synthetic_demo` | `kaggle_dataset` | `real_5g`.
* Pour utiliser les données réelles : Settings → « Exporter real_network_metrics.csv », l'uploader comme
  Dataset Kaggle, puis `DATA_SOURCE = "real_5g"`.
* Ne pas modifier les notebooks à la main pour changer le code partagé : modifier `backend/nexus_core/`
  puis `python tools/build_notebooks.py`.
