"""Base SQLite (fichier unique, aucun serveur à installer sur la VM)."""
from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL, source TEXT NOT NULL, ue_id TEXT, gnb_id TEXT, slice_type TEXT,
    latency_ms REAL, jitter_ms REAL, throughput_mbps REAL, packet_loss_pct REAL,
    cpu_pct REAL, mem_pct REAL, rsrp_dbm REAL, handover_event INTEGER,
    payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_metrics_src_ts ON metrics(source, ts);
CREATE INDEX IF NOT EXISTS ix_metrics_ue ON metrics(ue_id);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL, source TEXT, ue_id TEXT, slice_type TEXT, gnb_id TEXT,
    score REAL, threshold REAL, risk TEXT, predicted_type TEXT, metrics TEXT,
    status TEXT NOT NULL DEFAULT 'New', note TEXT, ledger_event_id TEXT
);
CREATE INDEX IF NOT EXISTS ix_alerts_ts ON alerts(ts);

CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL, source TEXT, ue_id TEXT, gnb_id TEXT, neighbor_gnb_id TEXT,
    probability REAL, decision INTEGER, observed INTEGER
);
CREATE INDEX IF NOT EXISTS ix_pred_ue ON predictions(ue_id, ts);

CREATE TABLE IF NOT EXISTS optimization_actions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL, kind TEXT, allocation TEXT, result TEXT, applied INTEGER, ledger_event_id TEXT
);

-- Blockchain locale : chaîne de blocs SHA-256 (mode NEXUS_BLOCKCHAIN_MODE=local)
CREATE TABLE IF NOT EXISTS ledger_blocks (
    height INTEGER PRIMARY KEY, ts TEXT, prev_hash TEXT, merkle_root TEXT, block_hash TEXT, n_events INTEGER
);
CREATE TABLE IF NOT EXISTS ledger_events (
    event_id TEXT PRIMARY KEY, block_height INTEGER, ts TEXT, event_type TEXT, source TEXT,
    payload_hash TEXT, tx_id TEXT
);
-- Données hors chaîne (le contenu complet) : c'est ICI qu'une falsification serait tentée
CREATE TABLE IF NOT EXISTS offchain_events (
    event_id TEXT PRIMARY KEY, payload TEXT NOT NULL, original_payload TEXT
);
"""


class DB:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        with self.lock:
            self.conn.executescript(SCHEMA_SQL)
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.conn.commit()

    def execute(self, sql, params=()):
        with self.lock:
            cur = self.conn.execute(sql, params)
            self.conn.commit()
            return cur

    def executemany(self, sql, seq):
        with self.lock:
            self.conn.executemany(sql, seq)
            self.conn.commit()

    def query(self, sql, params=()):
        with self.lock:
            return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def close(self):
        """Ferme la connexion (indispensable sous Windows avant de supprimer le fichier)."""
        with self.lock:
            self.conn.close()

    def one(self, sql, params=()):
        r = self.query(sql, params)
        return r[0] if r else None


def dumps(o):
    return json.dumps(o, default=str, ensure_ascii=False)