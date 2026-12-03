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
