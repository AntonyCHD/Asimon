from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Generator

DEFAULT_DB = Path.home() / ".local" / "share" / "asimon" / "asimon.db"

_db_path: Path | None = None

SCHEMA = """\
CREATE TABLE IF NOT EXISTS settings (
    intent_timeout INTEGER NOT NULL DEFAULT 15,
    reason_timeout INTEGER NOT NULL DEFAULT 15
);

INSERT OR IGNORE INTO settings (rowid, intent_timeout, reason_timeout) VALUES (1, 15, 15);

CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    created_at TEXT NOT NULL,
    reason_worker TEXT,
    reason_trigger TEXT,
    reason_started_at TEXT,
    reason_last_heartbeat_at TEXT
);

CREATE TABLE IF NOT EXISTS facts (
    id TEXT NOT NULL,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    description TEXT NOT NULL,
    ooda_phase TEXT,
    ooda_cycle INTEGER,
    PRIMARY KEY (id, project_id)
);

CREATE TABLE IF NOT EXISTS intents (
    id TEXT NOT NULL,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    to_fact_id TEXT,
    description TEXT NOT NULL,
    creator TEXT NOT NULL,
    worker TEXT,
    ooda_phase TEXT,
    ooda_cycle INTEGER,
    last_heartbeat_at TEXT,
    created_at TEXT NOT NULL,
    concluded_at TEXT,
    PRIMARY KEY (id, project_id)
);

CREATE TABLE IF NOT EXISTS intent_sources (
    intent_id TEXT NOT NULL,
    project_id TEXT NOT NULL,
    fact_id TEXT NOT NULL,
    PRIMARY KEY (intent_id, project_id, fact_id),
    FOREIGN KEY (intent_id, project_id) REFERENCES intents(id, project_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS hints (
    id TEXT NOT NULL,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    creator TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (id, project_id)
);

CREATE TABLE IF NOT EXISTS counters (
    name TEXT PRIMARY KEY,
    value INTEGER NOT NULL DEFAULT 0
);

INSERT OR IGNORE INTO counters (name, value) VALUES ('project', 0);

CREATE TABLE IF NOT EXISTS scoped_counters (
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    value INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (project_id, kind)
);

CREATE TABLE IF NOT EXISTS challenge_runs (
    id TEXT NOT NULL,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    target_url TEXT NOT NULL,
    challenge_type TEXT NOT NULL DEFAULT 'Web CTF',
    goal TEXT NOT NULL,
    flag_pattern TEXT NOT NULL,
    allowed_hosts TEXT NOT NULL,
    max_rounds INTEGER NOT NULL,
    max_tool_calls INTEGER NOT NULL,
    max_seconds INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    created_at TEXT NOT NULL,
    completed_at TEXT,
    PRIMARY KEY (id, project_id)
);

CREATE TABLE IF NOT EXISTS tool_calls (
    id TEXT NOT NULL,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    challenge_id TEXT NOT NULL,
    intent_id TEXT,
    phase TEXT NOT NULL,
    tool_name TEXT NOT NULL,
    target TEXT NOT NULL,
    allowed INTEGER NOT NULL,
    status TEXT NOT NULL,
    summary TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (id, project_id),
    FOREIGN KEY (challenge_id, project_id) REFERENCES challenge_runs(id, project_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS flag_results (
    id TEXT NOT NULL,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    challenge_id TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    flag TEXT,
    pattern TEXT NOT NULL,
    source TEXT,
    evidence_excerpt TEXT,
    start_offset INTEGER,
    end_offset INTEGER,
    created_at TEXT NOT NULL,
    PRIMARY KEY (id, project_id),
    FOREIGN KEY (challenge_id, project_id) REFERENCES challenge_runs(id, project_id) ON DELETE CASCADE
);
"""

MIGRATIONS = (
    ("facts", "ooda_phase", "ALTER TABLE facts ADD COLUMN ooda_phase TEXT"),
    ("facts", "ooda_cycle", "ALTER TABLE facts ADD COLUMN ooda_cycle INTEGER"),
    ("intents", "ooda_phase", "ALTER TABLE intents ADD COLUMN ooda_phase TEXT"),
    ("intents", "ooda_cycle", "ALTER TABLE intents ADD COLUMN ooda_cycle INTEGER"),
    ("tool_calls", "intent_id", "ALTER TABLE tool_calls ADD COLUMN intent_id TEXT"),
    ("challenge_runs", "challenge_type", "ALTER TABLE challenge_runs ADD COLUMN challenge_type TEXT NOT NULL DEFAULT 'Web CTF'"),
)


def configure(path: Path, *, force: bool = False) -> None:
    global _db_path
    if _db_path is not None and not force:
        return
    _db_path = path
    _db_path.parent.mkdir(parents=True, exist_ok=True)
    with get_conn() as conn:
        conn.executescript(SCHEMA)
        for table, column, statement in MIGRATIONS:
            columns = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
            if column not in columns:
                conn.execute(statement)


@contextmanager
def get_conn() -> Generator[sqlite3.Connection, None, None]:
    assert _db_path is not None
    conn = sqlite3.connect(str(_db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
