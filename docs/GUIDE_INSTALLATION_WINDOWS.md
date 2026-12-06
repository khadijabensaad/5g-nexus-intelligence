# Installation — Windows 10 / 11

Prérequis : Python 3.10 à 3.12, Node.js 20 LTS (ou plus récent), Git.

## 1. Première installation

```powershell
cd C:\Projects\5G-NEXUS\5G-NEXUS\backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
cd ..\frontend
npm install
```

## 2. Lancer (deux terminaux)

```powershell
# Terminal 1 — backend (0.0.0.0 pour que les VM puissent envoyer leurs mesures)
cd C:\Projects\5G-NEXUS\5G-NEXUS\backend
.\.venv\Scripts\python -m uvicorn app.main:app --host 0.0.0.0 --port 8000

# Terminal 2 — interface
cd C:\Projects\5G-NEXUS\5G-NEXUS\frontend
npm run dev
```

Interface : http://localhost:5173 · API : http://127.0.0.1:8000/docs

Pare-feu Windows : autoriser le port 8000 sur le réseau privé (VirtualBox host-only).

## 3. Mise à jour depuis la v2

1. Remplacer les dossiers `backend`, `frontend/src`, `collector`, `deploy`, `blockchain`, `docs` par ceux de la v3.
2. `npm install` n'est pas nécessaire (dépendances inchangées).
3. Supprimer `backend\nexus.db` pour repartir d'une base propre (les nouvelles tables sont créées sinon automatiquement).

## 4. Tests

```powershell
cd C:\Projects\5G-NEXUS\5G-NEXUS\backend
.\.venv\Scripts\python tests\test_core.py
.\.venv\Scripts\python tests\test_v3.py
cd ..\blockchain\chaincode\nexus-events
node test\mock_test.js
```

## 5. Vérifier la 3D

`npm run dev`, puis pages « Jumeau numérique » et « Architecture 5G », bouton 3D. Ouvrir la console du navigateur (F12) : aucune erreur rouge attendue. Sans accélération graphique, la page propose la vue 2D.

## 6. Limites sous Windows

* Hyperledger Fabric n'est pas lancé sous Windows : la page Blockchain affiche « Fabric indisponible » et fonctionne avec le registre local.
* Docker Desktop est facultatif : sans lui, la page Déploiement indique que Docker ne répond pas.
