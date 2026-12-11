import sqlite3
from contextlib import contextmanager

from app.ai_command_center import create_router


def test_ai_command_center_schema_is_versioned_idempotent_and_preserves_data(tmp_path):
    database = tmp_path / "ai-migration.db"

    @contextmanager
    def connect():
        connection = sqlite3.connect(database)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    create_router(connect, lambda: None)
    with connect() as connection:
        versions = [
            row["version"]
            for row in connection.execute(
                "SELECT version FROM leadora_schema_migrations "
                "WHERE version LIKE '20261211_ai_command_center_%' ORDER BY version"
            )
        ]
        assert set(versions) == {
            "20261211_ai_command_center_v1",
            "20261211_ai_command_center_consent_revocation_v1",
        }
        assert connection.execute(
            "SELECT 1 FROM leadora_schema_migrations WHERE version='20261211_ai_evaluation_profiles_v1'"
        ).fetchone()
        assert connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='ai_evaluation_profiles'"
        ).fetchone()
        connection.execute(
            "INSERT INTO ai_workflows(tenant_id,customer_name,phone,need) "
            "VALUES(1,'Existing lead','+49123456789','Existing need')"
        )
        connection.commit()

    create_router(connect, lambda: None)
    with connect() as connection:
        lead = connection.execute(
            "SELECT customer_name,phone,need FROM ai_workflows WHERE tenant_id=1"
        ).fetchone()
        assert tuple(lead) == ("Existing lead", "+49123456789", "Existing need")
        versions = connection.execute(
            "SELECT COUNT(*) FROM leadora_schema_migrations "
            "WHERE version LIKE '20261211_ai_command_center_%'"
        ).fetchone()[0]
        assert versions == 2


def test_ai_consent_migration_preserves_pending_rows_and_adds_revoked_state(tmp_path):
    database = tmp_path / "legacy-consent.db"
    connection = sqlite3.connect(database)
    connection.row_factory = sqlite3.Row
    connection.executescript(
        """
        CREATE TABLE ai_consent_requests(
          id INTEGER PRIMARY KEY,tenant_id INTEGER NOT NULL,workflow_id INTEGER NOT NULL,
          token_hash TEXT NOT NULL UNIQUE,
          status TEXT NOT NULL DEFAULT 'pending'
            CHECK(status IN ('pending','granted','declined')),
          expires_at TEXT NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP,decided_at TEXT
        );
        INSERT INTO ai_consent_requests
          (id,tenant_id,workflow_id,token_hash,status,expires_at)
        VALUES(7,3,11,'legacy-hash','pending','2099-01-01');
        """
    )
    connection.commit()
    connection.close()

    @contextmanager
    def connect():
        conn = sqlite3.connect(database)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    create_router(connect, lambda: None)
    with connect() as conn:
        row = conn.execute(
            "SELECT id,tenant_id,workflow_id,token_hash,status,expires_at "
            "FROM ai_consent_requests WHERE id=7"
        ).fetchone()
        assert tuple(row) == (7,3,11,"legacy-hash","pending","2099-01-01")
        schema = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='ai_consent_requests'"
        ).fetchone()["sql"]
        assert "'revoked'" in schema.lower()


def test_ai_schema_migration_rolls_back_partial_ddl_and_version(tmp_path, monkeypatch):
    import app.ai_command_center_migration as migration

    broken = tmp_path / "broken-ai.sql"
    broken.write_text(
        "CREATE TABLE ai_partial_migration_artifact(id INTEGER PRIMARY KEY);\\n"
        "THIS IS NOT VALID SQL;\\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(migration, "MIGRATION_FILE", broken)
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row

    import pytest
    with pytest.raises(sqlite3.OperationalError):
        migration.apply_ai_command_center_migration(connection)

    artifact = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='ai_partial_migration_artifact'"
    ).fetchone()
    version = connection.execute(
        "SELECT 1 FROM leadora_schema_migrations WHERE version=?",
        (migration.MIGRATION_VERSION,),
    ).fetchone()
    assert artifact is None
    assert version is None
    connection.close()
