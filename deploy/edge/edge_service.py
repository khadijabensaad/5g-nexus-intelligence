#!/usr/bin/env python3
"""Atelier 12 — Service Edge minimal (bibliothèque standard Python).

Le même programme sert de service « Edge » (lancé près du gNB, VM2) et de service « central »
(lancé sur VM1 ou sur une machine distante). Le collecteur mesure le RTT vers les deux depuis l'UE.

  python3 edge_service.py --port 8090 --name edge
  GET /ping     -> {"name": "edge", "ts": ...}
  GET /work?ms=5 -> traitement CPU d'environ 5 ms (simule une inférence)
"""
import argparse
import hashlib
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

NAME = "edge"


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        u = urlparse(self.path)
        t0 = time.perf_counter()
        if u.path == "/work":
            ms = min(200.0, float(parse_qs(u.query).get("ms", ["5"])[0]))
            h = b"5g-nexus"
            while (time.perf_counter() - t0) * 1000 < ms:
                h = hashlib.sha256(h).digest()
        elif u.path != "/ping":
            self.send_error(404)
            return
        body = json.dumps({"name": NAME, "ts": time.time(), "proc_ms": round((time.perf_counter() - t0) * 1000, 2)}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8090)
    ap.add_argument("--name", default="edge")
    a = ap.parse_args()
    NAME = a.name
    print(f"service {NAME} sur :{a.port}")
    ThreadingHTTPServer(("0.0.0.0", a.port), H).serve_forever()
