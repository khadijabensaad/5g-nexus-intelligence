"""Point d'entrée FastAPI — 5G Nexus Intelligence.

Développement (Windows / Linux) :
    cd backend && uvicorn app.main:app --reload --port 8000
Production (VM Ubuntu) : service systemd `nexus-backend` (deploy/ubuntu/install.sh)
L'interface React compilée (frontend/dist) est servie par ce même serveur sur « / ».
"""
from __future__ import annotations

import asyncio
import json
import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # rend nexus_core importable

from fastapi import FastAPI  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from .api.lab_routes import lab_router  # noqa: E402
from .api.routes import router, ws_router  # noqa: E402
from .config import settings  # noqa: E402
from .services.hub import Hub  # noqa: E402
from .state import get_hub, set_hub, ws_clients  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("nexus")


async def live_loop():
    hub = get_hub()
    while True:
        try:
            snap = await asyncio.to_thread(hub.tick)
            if ws_clients:
                msg = json.dumps({"type": "tick", **snap}, default=str, allow_nan=False)
                for q in list(ws_clients):
                    if q.full():
                        try:
                            q.get_nowait()
                        except asyncio.QueueEmpty:
                            pass
                    q.put_nowait(msg)
        except Exception:  # la boucle ne doit jamais mourir
            log.exception("erreur dans la boucle temps réel")
        await asyncio.sleep(settings.tick_seconds)


@asynccontextmanager
async def lifespan(app: FastAPI):
    hub = Hub(settings)
    set_hub(hub)
    log.info("Source de données : %s | blockchain : %s", hub.source, hub.ledger.mode)
    task = asyncio.create_task(live_loop())   # le flux temps réel démarre immédiatement

    async def load_models():                  # modèles chargés / entraînés en arrière-plan
        status = await asyncio.to_thread(hub.models.ensure, settings.auto_train)
        log.info("Modèles : %s", status)

    models_task = asyncio.create_task(load_models())
    # préchargement du dataset de démonstration (première visite de « Données » instantanée)
    asyncio.create_task(asyncio.to_thread(lambda: hub._csv("synthetic_network_metrics.csv")))
    yield
    task.cancel()
    models_task.cancel()


app = FastAPI(title="5G Nexus Intelligence API", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False,
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(router)
app.include_router(lab_router)
app.include_router(ws_router)

dist = settings.frontend_dist
if dist.exists() and (dist / "index.html").exists():
    if (dist / "assets").exists():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        f = dist / full_path
        if full_path and f.is_file():
            return FileResponse(f)
        if full_path.startswith("api/"):
            return JSONResponse({"detail": "Not Found"}, status_code=404)
        return FileResponse(dist / "index.html")
else:
    @app.get("/", include_in_schema=False)
    def root():
        return {"app": "5G Nexus Intelligence API", "docs": "/docs",
                "frontend": "non compilé : cd frontend && npm install && npm run build"}
