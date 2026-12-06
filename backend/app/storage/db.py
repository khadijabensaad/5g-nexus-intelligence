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
-- Atelier 21 : ancrage asynchrone sur Hyperledger Fabric (pending -> committed | error)
CREATE TABLE IF NOT EXISTS fabric_anchors (
    event_id TEXT PRIMARY KEY, status TEXT NOT NULL, tx_id TEXT, channel_height INTEGER,
    submitted_at TEXT, committed_at TEXT, attempts INTEGER DEFAULT 0, error TEXT
);
CREATE INDEX IF NOT EXISTS ix_fabric_status ON fabric_anchors(status);
CREATE TABLE IF NOT EXISTS fabric_proofs (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, ok INTEGER, steps TEXT
);

-- Atelier 27 : Security Center
CREATE TABLE IF NOT EXISTS security_rulesets (
    version INTEGER PRIMARY KEY, ts TEXT, author TEXT, reason TEXT, rules TEXT NOT NULL, active INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS security_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, origin TEXT, component TEXT, level TEXT,
    message TEXT, run_id TEXT, data TEXT
);
CREATE INDEX IF NOT EXISTS ix_seclog_ts ON security_logs(ts);
CREATE TABLE IF NOT EXISTS security_runs (
    run_id TEXT PRIMARY KEY, ts TEXT, scenario TEXT, origin TEXT, status TEXT, result TEXT
);
CREATE TABLE IF NOT EXISTS mitigations (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, run_id TEXT, scenario TEXT, rules TEXT,
    ruleset_version INTEGER, previous_version INTEGER, operator TEXT, status TEXT,
    before_after TEXT, ledger_event_id TEXT
);

-- Atelier 28 : inventaire réel envoyé par le collecteur (NF Open5GS, gNB UERANSIM, Edge)
CREATE TABLE IF NOT EXISTS edge_measures (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, ue_id TEXT, edge_rtt_ms REAL, central_rtt_ms REAL
);
CREATE TABLE IF NOT EXISTS integration_runs (
    run_id TEXT PRIMARY KEY, ts TEXT, mode TEXT, steps TEXT
);
CREATE TABLE IF NOT EXISTS inventory (
    host TEXT PRIMARY KEY, role TEXT, received_at TEXT, data TEXT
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
