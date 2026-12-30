"""A small persistent queue of triggers, shared by listener and worker."""

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS triggers (
    candid TEXT PRIMARY KEY, object_id TEXT, source TEXT, ra REAL, dec REAL,
    jd REAL, received TEXT, due TEXT, status TEXT, attempts INTEGER DEFAULT 0,
    run_dir TEXT, message TEXT)
"""


class TriggerQueue:
    """Status: pending, running, done, failed, duplicate, unmatched, stale."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, timeout=30, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute(SCHEMA)
