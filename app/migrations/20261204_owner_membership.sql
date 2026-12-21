CREATE TABLE IF NOT EXISTS owner_center_memberships (
    id INTEGER PRIMARY KEY,
    product_key TEXT NOT NULL DEFAULT 'LEADORA' CHECK(product_key='LEADORA'),
    tenant_id INTEGER NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
    user_id INTEGER NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('owner','admin','auditor')),
    status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','suspended')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(product_key,tenant_id,user_id)
);
CREATE INDEX IF NOT EXISTS idx_owner_center_memberships_user
    ON owner_center_memberships(product_key,tenant_id,user_id,status);
