"""Encrypted, integrity-checked SQLite backup and non-destructive restore helpers."""
from __future__ import annotations

import argparse
import os
import sqlite3
import tempfile
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken


def _fernet(key: bytes | str) -> Fernet:
    raw = key.encode("ascii") if isinstance(key, str) else key
    try:
        return Fernet(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError("LEADORA_BACKUP_KEY must be a valid Fernet key") from exc


def encrypt_backup_payload(payload: bytes, key: bytes | str) -> bytes:
    if not isinstance(payload, (bytes, bytearray)):
        raise ValueError("backup payload must be bytes")
    return _fernet(key).encrypt(bytes(payload))


def _integrity_check(database_path: Path) -> None:
    try:
        with sqlite3.connect(str(database_path), timeout=10) as connection:
            result = connection.execute("PRAGMA quick_check").fetchone()
        if not result or result[0] != "ok":
            raise ValueError("backup database failed SQLite quick_check")
    except sqlite3.DatabaseError as exc:
        raise ValueError("backup payload is not a valid SQLite database") from exc


def _decrypt_to_temp(backup_path: Path, key: bytes | str, directory: Path) -> Path:
    try:
        encrypted = backup_path.read_bytes()
        raw = _fernet(key).decrypt(encrypted)
    except InvalidToken as exc:
        raise ValueError("backup authentication failed: wrong key or corrupted file") from exc
    except OSError as exc:
        raise ValueError("backup file cannot be read") from exc

    handle = tempfile.NamedTemporaryFile(prefix=".leadora-restore-", suffix=".sqlite", dir=directory, delete=False)
    temp_path = Path(handle.name)
    try:
        with handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        _integrity_check(temp_path)
        return temp_path
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise


def create_encrypted_backup(database_path: str | Path, backup_path: str | Path, key: bytes | str) -> dict:
    source_path, target_path = Path(database_path), Path(backup_path)
    if not source_path.is_file():
        raise FileNotFoundError("source SQLite database does not exist")
    target_path.parent.mkdir(parents=True, exist_ok=True)
    if target_path.exists():
        raise FileExistsError("backup target already exists; backups are never overwritten")

    snapshot_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(prefix=".leadora-snapshot-", suffix=".sqlite", dir=target_path.parent, delete=False) as handle:
            snapshot_path = Path(handle.name)
        with sqlite3.connect(str(source_path), timeout=30) as source, sqlite3.connect(str(snapshot_path), timeout=30) as snapshot:
            source.backup(snapshot)
        _integrity_check(snapshot_path)
        encrypted = encrypt_backup_payload(snapshot_path.read_bytes(), key)
        descriptor = os.open(target_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as output:
            output.write(encrypted)
            output.flush()
            os.fsync(output.fileno())
        return {"encrypted": True, "bytes": target_path.stat().st_size, "integrity": "ok"}
    finally:
        if snapshot_path is not None:
            snapshot_path.unlink(missing_ok=True)


def verify_encrypted_backup(backup_path: str | Path, key: bytes | str) -> dict:
    path = Path(backup_path)
    temp_path = _decrypt_to_temp(path, key, path.parent)
    try:
        return {"encrypted": True, "integrity": "ok", "database_bytes": temp_path.stat().st_size}
    finally:
        temp_path.unlink(missing_ok=True)


def restore_encrypted_backup(backup_path: str | Path, target_path: str | Path, key: bytes | str) -> dict:
    backup, target = Path(backup_path), Path(target_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        raise FileExistsError("restore target already exists; restore never overwrites a database")
    temp_path = _decrypt_to_temp(backup, key, target.parent)
    try:
        descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(descriptor, "wb") as output, temp_path.open("rb") as source:
                while chunk := source.read(1024 * 1024):
                    output.write(chunk)
                output.flush()
                os.fsync(output.fileno())
        except Exception:
            target.unlink(missing_ok=True)
            raise
        _integrity_check(target)
        return {"restored": True, "integrity": "ok", "database_bytes": target.stat().st_size}
    except Exception:
        target.unlink(missing_ok=True)
        raise
    finally:
        temp_path.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Encrypted LEADORA SQLite backup/restore utility")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("keygen", help="print a new Fernet key; store it outside the repository")
    backup = sub.add_parser("backup")
    backup.add_argument("--database", default=os.getenv("LEADORA_DB", "data/leadora.db"))
    backup.add_argument("--output", required=True)
    verify = sub.add_parser("verify")
    verify.add_argument("--backup", required=True)
    restore = sub.add_parser("restore")
    restore.add_argument("--backup", required=True)
    restore.add_argument("--target", required=True, help="new, non-existing database path; live DB is never overwritten")
    args = parser.parse_args()
    if args.command == "keygen":
        print(Fernet.generate_key().decode("ascii"))
        return
    key = os.getenv("LEADORA_BACKUP_KEY")
    if not key:
        parser.error("set LEADORA_BACKUP_KEY in the process environment; never put it in source control")
    if args.command == "backup":
        result = create_encrypted_backup(args.database, args.output, key)
    elif args.command == "verify":
        result = verify_encrypted_backup(args.backup, key)
    else:
        result = restore_encrypted_backup(args.backup, args.target, key)
    print(result)


if __name__ == "__main__":
    main()
