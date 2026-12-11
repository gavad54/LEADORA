CREATE TABLE IF NOT EXISTS ai_workflows(
 id INTEGER PRIMARY KEY,tenant_id INTEGER NOT NULL,customer_name TEXT NOT NULL,
 phone TEXT NOT NULL DEFAULT '',need TEXT NOT NULL DEFAULT '',
 source TEXT NOT NULL DEFAULT 'manual',stage TEXT NOT NULL DEFAULT 'lead',
 status TEXT NOT NULL DEFAULT 'active',consent_to_follow_up INTEGER NOT NULL DEFAULT 0,
 human_required INTEGER NOT NULL DEFAULT 0,next_action TEXT NOT NULL DEFAULT '',
 created_at TEXT DEFAULT CURRENT_TIMESTAMP,updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_aiwf_tenant_stage ON ai_workflows(tenant_id,stage,status);
CREATE TABLE IF NOT EXISTS ai_conversations(
 id INTEGER PRIMARY KEY,tenant_id INTEGER NOT NULL,customer_name TEXT NOT NULL DEFAULT '',
 phone TEXT NOT NULL DEFAULT '',channel TEXT NOT NULL DEFAULT 'web',
 consent_to_follow_up INTEGER NOT NULL DEFAULT 0,status TEXT NOT NULL DEFAULT 'open',
 created_at TEXT DEFAULT CURRENT_TIMESTAMP,updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS ai_messages(
 id INTEGER PRIMARY KEY,tenant_id INTEGER NOT NULL,conversation_id INTEGER NOT NULL,
 role TEXT NOT NULL,content TEXT NOT NULL,intent TEXT NOT NULL DEFAULT 'general',
 agent_id TEXT NOT NULL DEFAULT 'sales_chat',created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_aimsg_conversation ON ai_messages(tenant_id,conversation_id,id);
CREATE TABLE IF NOT EXISTS ai_approvals(
 id INTEGER PRIMARY KEY,tenant_id INTEGER NOT NULL,workflow_id INTEGER,action TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'pending',requested_by TEXT NOT NULL DEFAULT 'ai',
 decided_by INTEGER,note TEXT NOT NULL DEFAULT '',created_at TEXT DEFAULT CURRENT_TIMESTAMP,decided_at TEXT
);
CREATE TABLE IF NOT EXISTS ai_audit_events(
 id INTEGER PRIMARY KEY,tenant_id INTEGER NOT NULL,actor_type TEXT NOT NULL,actor_id INTEGER,
 event_type TEXT NOT NULL,entity_type TEXT NOT NULL,entity_id INTEGER,
 detail_json TEXT NOT NULL DEFAULT '{}',created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS ai_agent_tasks(
 id INTEGER PRIMARY KEY,tenant_id INTEGER NOT NULL,workflow_id INTEGER NOT NULL,
 agent_id TEXT NOT NULL,task_type TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'queued',
 priority INTEGER NOT NULL DEFAULT 50,input_json TEXT NOT NULL DEFAULT '{}',
 output_json TEXT NOT NULL DEFAULT '{}',created_at TEXT DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_ai_tasks_tenant_status ON ai_agent_tasks(tenant_id,status,priority);
CREATE TABLE IF NOT EXISTS ai_agent_evaluations(
 id INTEGER PRIMARY KEY,tenant_id INTEGER NOT NULL,agent_id TEXT NOT NULL,task_id INTEGER,
 metric TEXT NOT NULL,expected_value TEXT NOT NULL,observed_value TEXT NOT NULL,
 score REAL NOT NULL CHECK(score>=0 AND score<=1),notes TEXT NOT NULL DEFAULT '',
 created_by INTEGER NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_ai_agent_evaluations_tenant_agent
 ON ai_agent_evaluations(tenant_id,agent_id,id);
CREATE TABLE IF NOT EXISTS ai_followups(
 id INTEGER PRIMARY KEY,tenant_id INTEGER NOT NULL,workflow_id INTEGER NOT NULL,
 channel TEXT NOT NULL DEFAULT 'web',status TEXT NOT NULL DEFAULT 'queued',
 due_at TEXT NOT NULL,draft TEXT NOT NULL DEFAULT '',
 created_at TEXT DEFAULT CURRENT_TIMESTAMP,updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_ai_followups_due ON ai_followups(tenant_id,status,due_at);
CREATE TABLE IF NOT EXISTS ai_consent_requests(
 id INTEGER PRIMARY KEY,tenant_id INTEGER NOT NULL,workflow_id INTEGER NOT NULL,
 token_hash TEXT NOT NULL UNIQUE,status TEXT NOT NULL DEFAULT 'pending'
 CHECK(status IN ('pending','granted','declined','revoked')),
 expires_at TEXT NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP,decided_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_ai_consent_requests_tenant_workflow
 ON ai_consent_requests(tenant_id,workflow_id,status);
