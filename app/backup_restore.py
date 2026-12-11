"""Encrypted, integrity-checked SQLite backup and non-destructive restore helpers."""
from __future__ import annotations

import argparse
import json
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



TENANT_JSON_TABLE_COLUMNS = {
    "products": {"id", "sku", "name", "price", "stock"},
    "customers": {"id", "name", "phone"},
    "invoices": {"id", "customer_id", "invoice_number", "issue_date", "due_date", "amount", "note", "created_at"},
    "payments": {"id", "invoice_id", "paid_at", "amount", "method", "reference"},
    "expenses": {"id", "title", "category", "amount", "due_date", "status", "created_at"},
    "opportunities": {"id", "title", "customer_id", "source", "stage", "estimated_value", "expected_close_date", "last_contact_date", "lost_reason", "created_at"},
    "campaigns": {"id", "name", "channel", "spend", "leads", "conversions", "revenue", "start_date", "end_date"},
    "agent_actions": {"id", "agent", "severity", "title", "rationale", "recommendation", "status", "sensitive", "created_at"},
    "prospect_leads": {"id", "osm_type", "osm_id", "name", "category", "subcategory", "phone", "website", "street", "neighbourhood", "suburb", "city", "region", "postcode", "latitude", "longitude", "address", "source", "source_url", "tags_json", "status", "first_seen_at", "last_seen_at"},
    "prospecting_runs": {"id", "latitude", "longitude", "radius_m", "category", "result_count", "status", "error_message", "created_at"},
    "audit_log": {"id", "action", "created_at"},
}


def _validated_tenant_json_payload(raw: bytes, expected_tenant_id: str | int) -> tuple[dict, dict]:
    if not isinstance(raw, (bytes, bytearray)) or len(raw) > 25 * 1024 * 1024:
        raise ValueError("tenant JSON backup exceeds the allowed size")
    try:
        payload = json.loads(bytes(raw).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("tenant JSON backup is not valid UTF-8 JSON") from exc
    if not isinstance(payload, dict) or payload.get("format") != "leadora-tenant-backup-v2":
        raise ValueError("unsupported tenant JSON backup format")
    tenant = payload.get("tenant")
    if not isinstance(tenant, dict) or str(tenant.get("id")) != str(expected_tenant_id):
        raise ValueError("tenant JSON backup does not match the requested tenant")
    if not isinstance(tenant.get("name"), str) or not isinstance(tenant.get("industry"), str):
        raise ValueError("tenant metadata is invalid")
    tables = payload.get("tables")
    if not isinstance(tables, dict) or not set(tables).issubset(TENANT_JSON_TABLE_COLUMNS):
        raise ValueError("tenant JSON backup contains unknown tables")
    counts = {}
    for table, rows in tables.items():
        if not isinstance(rows, list):
            raise ValueError("tenant JSON table rows must be arrays")
        allowed = TENANT_JSON_TABLE_COLUMNS[table]
        seen_ids = set()
        for row in rows:
            if not isinstance(row, dict) or set(row) != allowed:
                raise ValueError("tenant JSON row schema mismatch: " + table)
            ident = row.get("id")
            if not isinstance(ident, int) or isinstance(ident, bool) or ident <= 0 or ident in seen_ids:
                raise ValueError("tenant JSON row identifier is invalid: " + table)
            seen_ids.add(ident)
            if any(isinstance(value, (dict, list)) for value in row.values()):
                raise ValueError("nested values are not allowed in tenant JSON rows")
        counts[table] = len(rows)
    return payload, counts


def _decrypt_payload(backup_path: Path, key: bytes | str) -> bytes:
    try:
        encrypted = backup_path.read_bytes()
        return _fernet(key).decrypt(encrypted)
    except InvalidToken as exc:
        raise ValueError("backup authentication failed: wrong key or corrupted file") from exc
    except OSError as exc:
        raise ValueError("backup file cannot be read") from exc


def verify_encrypted_json_backup(backup_path: str | Path, key: bytes | str, expected_tenant_id: str | int) -> dict:
    raw = _decrypt_payload(Path(backup_path), key)
    payload, counts = _validated_tenant_json_payload(raw, expected_tenant_id)
    return {"encrypted": True, "format": payload["format"], "tenant_id": str(expected_tenant_id),
            "integrity": "ok", "table_counts": counts, "payload_bytes": len(raw)}


def restore_encrypted_json_backup(backup_path: str | Path, target_path: str | Path, key: bytes | str,
                                  expected_tenant_id: str | int) -> dict:
    backup, target = Path(backup_path), Path(target_path)
    raw = _decrypt_payload(backup, key)
    payload, counts = _validated_tenant_json_payload(raw, expected_tenant_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as output:
            output.write(raw)
            output.flush()
            os.fsync(output.fileno())
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return {"restored": True, "format": payload["format"], "tenant_id": str(expected_tenant_id),
            "integrity": "ok", "table_counts": counts, "bytes": target.stat().st_size}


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
        try:
            with os.fdopen(descriptor, "wb") as output:
                output.write(encrypted)
                output.flush()
                os.fsync(output.fileno())
        except Exception:
            # A failed write must not leave a truncated artifact that looks like a backup.
            target_path.unlink(missing_ok=True)
            raise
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
    verify_json = sub.add_parser("verify-json", help="authenticate and validate a tenant JSON snapshot without writing it")
    verify_json.add_argument("--backup", required=True)
    verify_json.add_argument("--tenant-id", required=True)
    restore_json = sub.add_parser("restore-json", help="restore a tenant JSON snapshot to a new isolated staging file")
    restore_json.add_argument("--backup", required=True)
    restore_json.add_argument("--target", required=True, help="new, non-existing isolated staging file; never a live database")
    restore_json.add_argument("--tenant-id", required=True)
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
    elif args.command == "restore":
        result = restore_encrypted_backup(args.backup, args.target, key)
    elif args.command == "verify-json":
        result = verify_encrypted_json_backup(args.backup, key, args.tenant_id)
    else:
        result = restore_encrypted_json_backup(args.backup, args.target, key, args.tenant_id)
    print(result)


if __name__ == "__main__":
    main()
