"""Explicit tenant-scoped owner membership management for LEADORA."""
import sqlite3


def set_owner_membership(connection: sqlite3.Connection, tenant_id: int, user_id: int,
                         role: str = "owner", status: str = "active") -> None:
    if not isinstance(tenant_id, int) or isinstance(tenant_id, bool) or tenant_id <= 0:
        raise ValueError("invalid_tenant_id")
    if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0:
        raise ValueError("invalid_user_id")
    if role not in ("owner", "admin", "auditor"):
        raise ValueError("invalid_owner_role")
    if status not in ("active", "suspended"):
        raise ValueError("invalid_membership_status")
    tenant = connection.execute("SELECT 1 FROM tenants WHERE id=?", (tenant_id,)).fetchone()
    if not tenant:
        raise ValueError("tenant_not_found")
    member = connection.execute(
        "SELECT 1 FROM users WHERE id=? AND tenant_id=?", (user_id, tenant_id)
    ).fetchone()
    if not member:
        raise ValueError("user_not_in_tenant")
    connection.execute(
        """INSERT INTO owner_center_memberships(product_key,tenant_id,user_id,role,status)
           VALUES('LEADORA',?,?,?,?)
           ON CONFLICT(product_key,tenant_id,user_id) DO UPDATE SET
             role=excluded.role,status=excluded.status,updated_at=CURRENT_TIMESTAMP""",
        (tenant_id, user_id, role, status),
    )
