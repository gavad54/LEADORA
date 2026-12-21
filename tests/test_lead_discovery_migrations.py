import sqlite3
from contextlib import contextmanager
from pathlib import Path

from fastapi import FastAPI

from app.lead_discovery import install_lead_discovery


def test_lead_discovery_schema_is_versioned_idempotent_and_preserves_leads(tmp_path):
    database = tmp_path / "lead-discovery-migration.db"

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

    install_lead_discovery(FastAPI(), connect, lambda: None, Path(tmp_path))
    with connect() as connection:
        versions = connection.execute(
            "SELECT version FROM leadora_schema_migrations "
            "WHERE version='20261211_lead_discovery_v1'"
        ).fetchall()
        assert len(versions) == 1
        connection.execute(
            "INSERT INTO discovered_leads(tenant_id,name,url,summary,lead_type,source) "
            "VALUES(1,'Existing lead','https://example.test/lead','Public business page','customers','test')"
        )
        connection.commit()

    install_lead_discovery(FastAPI(), connect, lambda: None, Path(tmp_path))
    with connect() as connection:
        row = connection.execute(
            "SELECT name,url,summary FROM discovered_leads WHERE tenant_id=1"
        ).fetchone()
        assert tuple(row) == (
            "Existing lead",
            "https://example.test/lead",
            "Public business page",
        )
        count = connection.execute(
            "SELECT COUNT(*) FROM leadora_schema_migrations "
            "WHERE version='20261211_lead_discovery_v1'"
        ).fetchone()[0]
        assert count == 1
