CREATE TABLE IF NOT EXISTS owner_center_modules(
 id INTEGER PRIMARY KEY, tenant_id INTEGER NOT NULL REFERENCES tenants(id),
 module_key TEXT NOT NULL, name TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
 category TEXT NOT NULL DEFAULT 'general', version TEXT NOT NULL DEFAULT '1.0.0',
 status TEXT NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','validating','enabled','suspended','deprecated')),
 manifest_json TEXT NOT NULL DEFAULT '{}', dependencies_json TEXT NOT NULL DEFAULT '[]',
 created_by INTEGER NOT NULL, approved_by INTEGER, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(tenant_id,module_key)
);
CREATE TABLE IF NOT EXISTS owner_center_revenue_engines(
 id INTEGER PRIMARY KEY, tenant_id INTEGER NOT NULL REFERENCES tenants(id),
 engine_key TEXT NOT NULL, name TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
 revenue_model TEXT NOT NULL, pricing_unit TEXT NOT NULL, pricing_json TEXT NOT NULL DEFAULT '{}',
 billing_period TEXT NOT NULL DEFAULT 'one_time', currency TEXT NOT NULL DEFAULT 'IRR',
 status TEXT NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','validating','enabled','suspended','deprecated')),
 linked_modules_json TEXT NOT NULL DEFAULT '[]', created_by INTEGER NOT NULL, approved_by INTEGER,
 created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(tenant_id,engine_key)
);
CREATE TABLE IF NOT EXISTS owner_center_audit(
 id INTEGER PRIMARY KEY, tenant_id INTEGER NOT NULL, actor_id INTEGER NOT NULL,
 action TEXT NOT NULL, target_type TEXT NOT NULL, target_key TEXT NOT NULL,
 before_json TEXT, after_json TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS owner_center_ai_findings(
 id INTEGER PRIMARY KEY, tenant_id INTEGER NOT NULL, severity TEXT NOT NULL,
 category TEXT NOT NULL, target_type TEXT NOT NULL, target_key TEXT NOT NULL,
 evidence_json TEXT NOT NULL DEFAULT '{}', root_cause TEXT NOT NULL, proposed_fix TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'detected' CHECK(status IN ('detected','triaged','approved','testing','resolved','rejected')),
 created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
