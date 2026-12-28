-- Schema SQLite do PoE 2 Autonomous Loot & Pricing Engine (versão 1)
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    mode TEXT NOT NULL DEFAULT 'A',
    league TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'running',
    config_json TEXT,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS stashes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    folder TEXT,
    tab_type TEXT NOT NULL DEFAULT 'normal',
    columns INTEGER NOT NULL,
    rows INTEGER NOT NULL,
    league TEXT,
    calibration_json TEXT,
    UNIQUE(name, folder)
);

CREATE TABLE IF NOT EXISTS captures (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER REFERENCES sessions(id) ON DELETE CASCADE,
    stash_id INTEGER REFERENCES stashes(id),
    col INTEGER,
    row INTEGER,
    width INTEGER NOT NULL DEFAULT 1,
    height INTEGER NOT NULL DEFAULT 1,
    anchor_col INTEGER,
    anchor_row INTEGER,
    raw_text TEXT NOT NULL,
    captured_at TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'auto',
    status TEXT NOT NULL DEFAULT 'ok',
    error TEXT
);
CREATE INDEX IF NOT EXISTS idx_captures_session ON captures(session_id, status);

CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    capture_id INTEGER REFERENCES captures(id) ON DELETE SET NULL,
    session_id INTEGER REFERENCES sessions(id) ON DELETE CASCADE,
    stash_id INTEGER REFERENCES stashes(id),
    col INTEGER,
    row INTEGER,
    fingerprint TEXT NOT NULL,
    family TEXT,
    item_class TEXT,
    rarity TEXT,
    name TEXT,
    base_type TEXT,
    item_level INTEGER,
    stack_size INTEGER,
    flags_json TEXT,
    parsed_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_items_session_pos ON items(session_id, stash_id, col, row);
CREATE INDEX IF NOT EXISTS idx_items_fingerprint ON items(fingerprint);

CREATE TABLE IF NOT EXISTS valuations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id INTEGER REFERENCES items(id) ON DELETE CASCADE,
    session_id INTEGER,
    strategy TEXT NOT NULL,
    tier TEXT NOT NULL,
    confidence TEXT NOT NULL,
    estimated_ex REAL,
    estimated_div REAL,
    low_ex REAL,
    high_ex REAL,
    suggested_amount REAL,
    suggested_currency TEXT,
    reason TEXT,
    samples_used INTEGER NOT NULL DEFAULT 0,
    samples_total INTEGER NOT NULL DEFAULT 0,
    outliers_removed INTEGER NOT NULL DEFAULT 0,
    query_json TEXT,
    relaxation_level INTEGER NOT NULL DEFAULT 0,
    trade_url TEXT,
    details_json TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_valuations_item ON valuations(item_id);

CREATE TABLE IF NOT EXISTS price_quotes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    valuation_id INTEGER NOT NULL REFERENCES valuations(id) ON DELETE CASCADE,
    listing_id TEXT,
    price_ex REAL,
    currency TEXT,
    amount REAL,
    seller TEXT,
    indexed_at TEXT,
    included INTEGER NOT NULL DEFAULT 1,
    exclusion_reason TEXT
);

CREATE TABLE IF NOT EXISTS price_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER REFERENCES sessions(id) ON DELETE CASCADE,
    item_id INTEGER REFERENCES items(id) ON DELETE CASCADE,
    priority INTEGER NOT NULL DEFAULT 100,
    status TEXT NOT NULL DEFAULT 'pending',
    attempts INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS market_cache (
    cache_key TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_market_cache_expires ON market_cache(expires_at);

CREATE TABLE IF NOT EXISTS currency_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    league TEXT NOT NULL,
    source TEXT NOT NULL,
    base TEXT NOT NULL,
    rates_json TEXT NOT NULL,
    fetched_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS rate_limit_state (
    bucket TEXT PRIMARY KEY,
    state_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS request_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    bucket TEXT,
    method TEXT,
    url TEXT,
    status INTEGER,
    duration_ms REAL,
    rate_headers_json TEXT
);

CREATE TABLE IF NOT EXISTS user_feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    action TEXT NOT NULL,
    note TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER,
    ts TEXT NOT NULL,
    level TEXT NOT NULL,
    component TEXT,
    message TEXT NOT NULL,
    context_json TEXT
);
CREATE INDEX IF NOT EXISTS idx_events_session ON events(session_id, ts);
