"""Explicit, ordered SQLite migrations for the LEADORA owner/AI center."""
from pathlib import Path
import sqlite3

MIGRATIONS = (
    ("20261204_owner_center_v1", Path(__file__).resolve().parent / "migrations" / "20261204_owner_center.sql"),
    ("20261204_owner_membership_v1", Path(__file__).resolve().parent / "migrations" / "20261204_owner_membership.sql"),
)


def apply_owner_center_migration(connection: sqlite3.Connection) -> bool:
    connection.execute(
        """CREATE TABLE IF NOT EXISTS leadora_schema_migrations (
            version TEXT PRIMARY KEY,
            applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )"""
    )
    applied_any = False
    for version, migration_file in MIGRATIONS:
        existing = connection.execute(
            "SELECT 1 FROM leadora_schema_migrations WHERE version = ?",
            (version,),
        ).fetchone()
        if existing:
            continue
        sql = migration_file.read_text(encoding="utf-8")
        script = (
            "BEGIN IMMEDIATE;\n"
            + sql
            + "\nINSERT INTO leadora_schema_migrations(version) VALUES ('"
            + version
            + "');\nCOMMIT;\n"
        )
        try:
            connection.executescript(script)
        except Exception:
            connection.rollback()
            raise
        applied_any = True
    return applied_any
