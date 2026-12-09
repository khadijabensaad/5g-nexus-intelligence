-- Base SQLite du backend (backend/nexus.db), créée automatiquement au démarrage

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
