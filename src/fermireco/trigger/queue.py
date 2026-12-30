"""A small persistent queue of triggers, shared by listener and worker."""

import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

from ..io.fink import Alert
from ..timeutils import jd_to_mjd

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

    def add(
        self,
        alert: Alert,
        source: str | None,
        now: datetime,
        cooldown_hours: float,
        delay_hours: float,
        max_age_hours: float = 72.0,
    ) -> str:
        """Store an alert and return what was decided about it."""
        if self.db.execute(
            "SELECT 1 FROM triggers WHERE candid = ?", (alert.candid,)
        ).fetchone():
            return "seen"
        since = (now - timedelta(hours=cooldown_hours)).isoformat()
        recent = self.db.execute(
            "SELECT 1 FROM triggers WHERE source = ? AND received > ? "
            "AND status IN ('pending', 'running', 'done', 'failed')",
            (source, since),
        ).fetchone()
        observed = datetime.fromtimestamp(jd_to_mjd(alert.jd) * 86400, UTC)
        stale = now - observed > timedelta(hours=max_age_hours)
        status = (
            "unmatched"
            if source is None
            else "stale"
            if stale
            else "duplicate"
            if recent
            else "pending"
        )
        due = (now + timedelta(hours=delay_hours)).isoformat()
        self.db.execute(
            "INSERT INTO triggers (candid, object_id, source, ra, dec, jd, "
            "received, due, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                alert.candid,
                alert.object_id,
                source,
                alert.ra,
                alert.dec,
                alert.jd,
                now.isoformat(),
                due,
                status,
            ),
        )
        return status
