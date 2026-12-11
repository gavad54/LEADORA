"""Explicit, ordered migration for tenant-scoped lead ICP profiles and scores."""
from pathlib import Path
import sqlite3

VERSION = "20261211_lead_discovery_scoring_v1"
MIGRATION_FILE = Path(__file__).resolve().parent / "migrations" / "20261211_lead_discovery_scoring.sql"


def apply_lead_discovery_migration(connection: sqlite3.Connection) -> bool:
    connection.execute(
        """CREATE TABLE IF NOT EXISTS leadora_schema_migrations (
            version TEXT PRIMARY KEY,
            applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )"""
    )
    if connection.execute(
        "SELECT 1 FROM leadora_schema_migrations WHERE version=?", (VERSION,)
    ).fetchone():
        return False
    script = (
        "BEGIN IMMEDIATE;\n"
        + MIGRATION_FILE.read_text(encoding="utf-8")
        + "\nINSERT INTO leadora_schema_migrations(version) VALUES ('"
        + VERSION
        + "');\nCOMMIT;\n"
    )
    try:
        connection.executescript(script)
    except Exception:
        connection.rollback()
        raise
    return True
