"""Explicit, ordered migrations for tenant-scoped LEADORA lead discovery and scoring."""
from pathlib import Path
import sqlite3

BASE_VERSION = "20261211_lead_discovery_v1"
SCORING_VERSION = "20261211_lead_discovery_scoring_v1"
BASE_MIGRATION_FILE = Path(__file__).resolve().parent / "migrations" / "20261211_lead_discovery.sql"
SCORING_MIGRATION_FILE = Path(__file__).resolve().parent / "migrations" / "20261211_lead_discovery_scoring.sql"


def _ensure_migration_ledger(connection: sqlite3.Connection) -> None:
    connection.execute(
        """CREATE TABLE IF NOT EXISTS leadora_schema_migrations (
            version TEXT PRIMARY KEY,
            applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )"""
    )
    connection.commit()


def _apply_one(connection: sqlite3.Connection, version: str, migration_file: Path) -> bool:
    if connection.execute(
        "SELECT 1 FROM leadora_schema_migrations WHERE version=?", (version,)
    ).fetchone():
        return False
    script = (
        "BEGIN IMMEDIATE;\\n"
        + migration_file.read_text(encoding="utf-8")
        + "\\nINSERT OR IGNORE INTO leadora_schema_migrations(version) VALUES ('"
        + version
        + "');\\nCOMMIT;\\n"
    )
    try:
        connection.executescript(script)
    except Exception:
        connection.rollback()
        raise
    return True


def apply_lead_discovery_migration(connection: sqlite3.Connection) -> bool:
    """Create the base discovery tables and scoring tables once, preserving existing rows."""
    _ensure_migration_ledger(connection)
    base_applied = _apply_one(connection, BASE_VERSION, BASE_MIGRATION_FILE)
    scoring_applied = _apply_one(connection, SCORING_VERSION, SCORING_MIGRATION_FILE)
    return base_applied or scoring_applied
