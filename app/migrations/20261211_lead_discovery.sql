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
CREATE TABLE IF NOT EXISTS lead_discovery_profiles(
 tenant_id INTEGER PRIMARY KEY, profile_json TEXT NOT NULL,
 version INTEGER NOT NULL DEFAULT 1, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS discovered_lead_scores(
 id INTEGER PRIMARY KEY, tenant_id INTEGER NOT NULL, lead_id INTEGER NOT NULL,
 profile_version INTEGER NOT NULL,
 fit_score INTEGER NOT NULL CHECK(fit_score BETWEEN 0 AND 100),
 quality_score INTEGER NOT NULL CHECK(quality_score BETWEEN 0 AND 100),
 score_band TEXT NOT NULL CHECK(score_band IN ('low','medium','high')),
 explanation_json TEXT NOT NULL, scored_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(tenant_id,lead_id,profile_version)
);
CREATE INDEX IF NOT EXISTS idx_discovered_lead_scores_tenant_score
 ON discovered_lead_scores(tenant_id,profile_version,fit_score DESC);
