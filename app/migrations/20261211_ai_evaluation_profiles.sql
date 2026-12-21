CREATE TABLE IF NOT EXISTS ai_evaluation_profiles(
 tenant_id INTEGER PRIMARY KEY,
 weights_json TEXT NOT NULL,
 band_thresholds_json TEXT NOT NULL,
 version INTEGER NOT NULL DEFAULT 1,
 updated_by INTEGER NOT NULL,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
