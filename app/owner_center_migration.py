"""Explicit, versioned SQLite migration for the LEADORA owner/AI center."""
from pathlib import Path
import sqlite3

MIGRATION_VERSION = "20261204_owner_center_v1"
MIGRATION_FILE = Path(__file__).resolve().parent / "migrations" / "20261204_owner_center.sql"


def apply_owner_center_migration(connection: sqlite3.Connection) -> bool:
    connection.execute(
        """CREATE TABLE IF NOT EXISTS leadora_schema_migrations (
            version TEXT PRIMARY KEY,
            applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )"""
    )
    existing = connection.execute(
        "SELECT 1 FROM leadora_schema_migrations WHERE version = ?",
        (MIGRATION_VERSION,),
    ).fetchone()
    if existing:
        return False

    sql = MIGRATION_FILE.read_text(encoding="utf-8")
    script = (
        "BEGIN IMMEDIATE;\n"
        + sql
        + "\nINSERT INTO leadora_schema_migrations(version) VALUES ('"
        + MIGRATION_VERSION
        + "');\nCOMMIT;\n"
    )
    try:
        connection.executescript(script)
    except Exception:
        connection.rollback()
        raise
    return True
