"""État global partagé (instance unique du Hub + abonnés WebSocket)."""
from __future__ import annotations

import asyncio

_hub = None
ws_clients: set[asyncio.Queue] = set()


def set_hub(h):
    global _hub
    _hub = h


def get_hub():
    if _hub is None:
        raise RuntimeError("Hub non initialisé")
    return _hub
