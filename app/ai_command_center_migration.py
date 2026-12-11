"""Versioned, transactional schema migrations for the LEADORA AI command center."""
from pathlib import Path
import sqlite3

MIGRATION_VERSION = "20261211_ai_command_center_v1"
CONSENT_REVOCATION_VERSION = "20261211_ai_command_center_consent_revocation_v1"
EVALUATION_PROFILE_VERSION = "20261211_ai_evaluation_profiles_v1"
EVALUATION_PROFILE_FILE = Path(__file__).resolve().parent / "migrations" / "20261211_ai_evaluation_profiles.sql"
MIGRATION_FILE = Path(__file__).resolve().parent / "migrations" / "20261211_ai_command_center.sql"


def _ensure_migration_ledger(connection: sqlite3.Connection) -> None:
    connection.execute(
        """CREATE TABLE IF NOT EXISTS leadora_schema_migrations (
            version TEXT PRIMARY KEY,
            applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )"""
    )
    connection.commit()


def _is_applied(connection: sqlite3.Connection, version: str) -> bool:
    return connection.execute(
        "SELECT 1 FROM leadora_schema_migrations WHERE version = ?", (version,)
    ).fetchone() is not None


def _apply_schema(connection: sqlite3.Connection) -> bool:
    if _is_applied(connection, MIGRATION_VERSION):
        return False
    sql = MIGRATION_FILE.read_text(encoding="utf-8")
    script = (
        "BEGIN IMMEDIATE;\n"
        + sql
        + "\nINSERT OR IGNORE INTO leadora_schema_migrations(version) VALUES ('"
        + MIGRATION_VERSION
        + "');\nCOMMIT;\n"
    )
    try:
        connection.executescript(script)
    except Exception:
        connection.rollback()
        raise
    return True


def _upgrade_consent_revocation(connection: sqlite3.Connection) -> bool:
    if _is_applied(connection, CONSENT_REVOCATION_VERSION):
        return False
    connection.execute("BEGIN IMMEDIATE")
    try:
        # Re-check after acquiring the write lock: another worker may have
        # completed this migration while this connection was waiting.
        if _is_applied(connection, CONSENT_REVOCATION_VERSION):
            connection.commit()
            return False
        schema = connection.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='ai_consent_requests'"
        ).fetchone()
        if schema and "'revoked'" not in (schema["sql"] or "").lower():
            connection.execute(
                """CREATE TABLE ai_consent_requests_v2(
                    id INTEGER PRIMARY KEY,
                    tenant_id INTEGER NOT NULL,
                    workflow_id INTEGER NOT NULL,
                    token_hash TEXT NOT NULL UNIQUE,
                    status TEXT NOT NULL DEFAULT 'pending'
                      CHECK(status IN ('pending','granted','declined','revoked')),
                    expires_at TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    decided_at TEXT
                )"""
            )
            connection.execute(
                """INSERT INTO ai_consent_requests_v2
                    (id,tenant_id,workflow_id,token_hash,status,expires_at,created_at,decided_at)
                   SELECT id,tenant_id,workflow_id,token_hash,status,expires_at,created_at,decided_at
                   FROM ai_consent_requests"""
            )
            connection.execute("DROP TABLE ai_consent_requests")
            connection.execute(
                "ALTER TABLE ai_consent_requests_v2 RENAME TO ai_consent_requests"
            )
            connection.execute(
                """CREATE INDEX idx_ai_consent_requests_tenant_workflow
                   ON ai_consent_requests(tenant_id,workflow_id,status)"""
            )
        connection.execute(
            "INSERT INTO leadora_schema_migrations(version) VALUES (?)",
            (CONSENT_REVOCATION_VERSION,),
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    return True


def _apply_evaluation_profile_schema(connection: sqlite3.Connection) -> bool:
    connection.execute("BEGIN IMMEDIATE")
    try:
        if _is_applied(connection, EVALUATION_PROFILE_VERSION):
            connection.commit()
            return False
        for statement in EVALUATION_PROFILE_FILE.read_text(encoding="utf-8").split(";"):
            if statement.strip():
                connection.execute(statement)
        connection.execute(
            "INSERT INTO leadora_schema_migrations(version) VALUES (?)",
            (EVALUATION_PROFILE_VERSION,),
        )
        connection.commit()
        return True
    except Exception:
        connection.rollback()
        raise


def apply_ai_command_center_migration(connection: sqlite3.Connection) -> bool:
    """Apply the AI schema once, then upgrade legacy consent constraints without data loss."""
    _ensure_migration_ledger(connection)
    schema_applied = _apply_schema(connection)
    consent_applied = _upgrade_consent_revocation(connection)
    evaluation_applied = _apply_evaluation_profile_schema(connection)
    return schema_applied or consent_applied or evaluation_applied
