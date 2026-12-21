CREATE TABLE IF NOT EXISTS lead_discovery_runs(
 id INTEGER PRIMARY KEY, tenant_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
 goal TEXT NOT NULL, profile_json TEXT NOT NULL, queries_json TEXT NOT NULL,
 provider TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS discovered_leads(
 id INTEGER PRIMARY KEY, tenant_id INTEGER NOT NULL, run_id INTEGER,
 name TEXT NOT NULL, url TEXT NOT NULL, summary TEXT NOT NULL DEFAULT '',
 lead_type TEXT NOT NULL DEFAULT 'unknown', source TEXT NOT NULL DEFAULT 'web_search',
 status TEXT NOT NULL DEFAULT 'new', confidence REAL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(tenant_id,url)
);
CREATE INDEX IF NOT EXISTS idx_discovered_leads_tenant_status
 ON discovered_leads(tenant_id,status);
