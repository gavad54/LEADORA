import sqlite3

import pytest
from cryptography.fernet import Fernet

from app.backup_restore import (
    create_encrypted_backup,
    encrypt_backup_payload,
    restore_encrypted_backup,
    verify_encrypted_backup,
)


def make_database(path):
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE business_records (id INTEGER PRIMARY KEY, value TEXT NOT NULL)")
        connection.execute("INSERT INTO business_records(value) VALUES ('before-backup')")


def test_encrypted_backup_restores_consistent_database_to_new_target(tmp_path):
    source = tmp_path / "source.sqlite"
    backup = tmp_path / "backup.enc"
    restored = tmp_path / "restored.sqlite"
    key = Fernet.generate_key()
    make_database(source)

    metadata = create_encrypted_backup(source, backup, key)
    assert metadata["encrypted"] is True
    assert backup.exists()
    assert b"before-backup" not in backup.read_bytes()
    assert verify_encrypted_backup(backup, key)["integrity"] == "ok"

    with sqlite3.connect(source) as connection:
        connection.execute("UPDATE business_records SET value='after-backup'")

    restored_metadata = restore_encrypted_backup(backup, restored, key)
    assert restored_metadata["restored"] is True
    with sqlite3.connect(restored) as connection:
        assert connection.execute("SELECT value FROM business_records").fetchone()[0] == "before-backup"


def test_backup_rejects_wrong_key_and_never_overwrites_restore_target(tmp_path):
    source = tmp_path / "source.sqlite"
    backup = tmp_path / "backup.enc"
    target = tmp_path / "existing.sqlite"
    key = Fernet.generate_key()
    make_database(source)
    create_encrypted_backup(source, backup, key)

    with pytest.raises(ValueError):
        verify_encrypted_backup(backup, Fernet.generate_key())

    target.write_bytes(b"keep-existing-data")
    with pytest.raises(FileExistsError):
        restore_encrypted_backup(backup, target, key)
    assert target.read_bytes() == b"keep-existing-data"


def test_tenant_snapshot_payload_is_authenticated_encrypted():
    key = Fernet.generate_key()
    payload = b'{"tenant_id": 7, "records": ["private"]}'
    encrypted = encrypt_backup_payload(payload, key)
    assert payload not in encrypted
    assert Fernet(key).decrypt(encrypted) == payload


def test_restore_rejects_tampered_backup_without_creating_target(tmp_path):
    source = tmp_path / "source.sqlite"
    backup = tmp_path / "backup.enc"
    target = tmp_path / "restored.sqlite"
    key = Fernet.generate_key()
    make_database(source)
    create_encrypted_backup(source, backup, key)

    damaged = bytearray(backup.read_bytes())
    damaged[-1] ^= 0x01
    backup.write_bytes(damaged)

    with pytest.raises(ValueError, match="backup authentication failed"):
        restore_encrypted_backup(backup, target, key)
    assert not target.exists()


def make_tenant_json_payload(tenant_id=17):
    import json
    return json.dumps({
        "format": "leadora-tenant-backup-v2",
        "created_at": "2026-12-04T00:00:00+00:00",
        "tenant": {"id": tenant_id, "name": "Tenant Test", "industry": "general"},
        "tables": {
            "products": [{"id": 1, "sku": "A-1", "name": "Item", "price": 12.5, "stock": 3}],
            "customers": [],
            "audit_log": [{"id": 2, "action": "test", "created_at": "2026-12-04T00:00:00"}]
        }
    }, ensure_ascii=False).encode("utf-8")


def test_encrypted_tenant_json_backup_verifies_and_restores_to_new_staging_file(tmp_path):
    from app.backup_restore import verify_encrypted_json_backup, restore_encrypted_json_backup
    key = Fernet.generate_key()
    backup = tmp_path / "tenant.json.enc"
    staging = tmp_path / "staging" / "tenant-restored.json"
    backup.write_bytes(encrypt_backup_payload(make_tenant_json_payload(), key))

    verified = verify_encrypted_json_backup(backup, key, 17)
    assert verified["integrity"] == "ok"
    assert verified["table_counts"] == {"products": 1, "customers": 0, "audit_log": 1}

    restored = restore_encrypted_json_backup(backup, staging, key, 17)
    assert restored["restored"] is True
    assert staging.read_bytes() == make_tenant_json_payload()
    assert staging.stat().st_mode & 0o777 == 0o600


def test_tenant_json_restore_rejects_wrong_key_tenant_and_tampered_payload(tmp_path):
    from app.backup_restore import verify_encrypted_json_backup, restore_encrypted_json_backup
    key = Fernet.generate_key()
    wrong_key = Fernet.generate_key()
    backup = tmp_path / "tenant.json.enc"
    backup.write_bytes(encrypt_backup_payload(make_tenant_json_payload(), key))
    with pytest.raises(ValueError, match="authentication failed"):
        verify_encrypted_json_backup(backup, wrong_key, 17)
    with pytest.raises(ValueError, match="requested tenant"):
        verify_encrypted_json_backup(backup, key, 18)
    backup.write_bytes(backup.read_bytes()[:-4] + b"bad!")
    with pytest.raises(ValueError, match="authentication failed"):
        restore_encrypted_json_backup(backup, tmp_path / "bad.json", key, 17)


def test_tenant_json_restore_rejects_schema_drift_and_never_overwrites(tmp_path):
    import json
    from app.backup_restore import restore_encrypted_json_backup
    key = Fernet.generate_key()
    invalid = json.dumps({
        "format": "leadora-tenant-backup-v2",
        "tenant": {"id": 17, "name": "Tenant", "industry": "general"},
        "tables": {"products": [{"id": 1, "unexpected": "field"}]}
    }).encode()
    backup = tmp_path / "invalid.json.enc"
    backup.write_bytes(encrypt_backup_payload(invalid, key))
    with pytest.raises(ValueError, match="schema mismatch"):
        restore_encrypted_json_backup(backup, tmp_path / "invalid.json", key, 17)

    valid_backup = tmp_path / "valid.json.enc"
    valid_backup.write_bytes(encrypt_backup_payload(make_tenant_json_payload(), key))
    target = tmp_path / "existing.json"
    target.write_text("keep-existing", encoding="utf-8")
    with pytest.raises(FileExistsError):
        restore_encrypted_json_backup(valid_backup, target, key, 17)
    assert target.read_text(encoding="utf-8") == "keep-existing"

def test_failed_backup_write_removes_partial_artifact(tmp_path, monkeypatch):
    import app.backup_restore as backup_restore

    source = tmp_path / "source.sqlite"
    backup = tmp_path / "failed-backup.enc"
    make_database(source)

    def fail_fsync(_fd):
        raise OSError("simulated storage failure")

    monkeypatch.setattr(backup_restore.os, "fsync", fail_fsync)
    with pytest.raises(OSError, match="simulated storage failure"):
        create_encrypted_backup(source, backup, Fernet.generate_key())
    assert not backup.exists()

