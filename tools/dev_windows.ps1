# Démarrage en développement sous Windows (PowerShell), depuis la racine du dépôt :
#   powershell -ExecutionPolicy Bypass -File tools\dev_windows.ps1
$root = Split-Path -Parent $PSScriptRoot
Set-Location "$root\backend"
if (-not (Test-Path .venv)) { py -3 -m venv .venv }
.\.venv\Scripts\python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
if (-not (Test-Path "$root\data\synthetic\synthetic_network_metrics.csv")) { .\.venv\Scripts\python -m nexus_core.generator --out "$root\data\synthetic" }
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\backend'; .\.venv\Scripts\uvicorn app.main:app --reload --port 8000"
Set-Location "$root\frontend"
if (-not (Test-Path node_modules)) { npm install }
npm run dev    # http://localhost:5173  (proxy /api et /ws -> 127.0.0.1:8000)
