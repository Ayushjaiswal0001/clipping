ALTER TABLE campaigns ADD COLUMN expiry_status TEXT NOT NULL DEFAULT 'UNKNOWN'
    CHECK (expiry_status IN ('UNKNOWN', 'UNEXPIRED', 'EXPIRED', 'STALE'));
ALTER TABLE campaigns ADD COLUMN expiry_checked_at TEXT;
ALTER TABLE campaigns ADD COLUMN accepting_clips INTEGER
    CHECK (accepting_clips IS NULL OR accepting_clips IN (0, 1));

CREATE TABLE IF NOT EXISTS campaign_evidence (
    campaign_id TEXT NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    fact_key TEXT NOT NULL,
    value_json TEXT,
    status TEXT NOT NULL
        CHECK (status IN ('OBSERVED', 'UNKNOWN', 'JOIN_REQUIRED', 'NOT_APPLICABLE', 'STALE')),
    evidence_url TEXT,
    observed_at TEXT NOT NULL,
    notes TEXT,
    PRIMARY KEY (campaign_id, fact_key)
);

CREATE TABLE IF NOT EXISTS submission_tasks (
    id TEXT PRIMARY KEY,
    campaign_id TEXT NOT NULL REFERENCES campaigns(id) ON DELETE RESTRICT,
    post_permalink TEXT NOT NULL UNIQUE,
    published_at TEXT NOT NULL,
    deadline_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'ACTION_REQUIRED'
        CHECK (status IN ('ACTION_REQUIRED', 'URGENT', 'EXPIRED', 'MANUALLY_REPORTED', 'CANCELLED')),
    manual_evidence TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_campaign_evidence_key ON campaign_evidence(fact_key, status);
CREATE INDEX IF NOT EXISTS idx_submission_tasks_deadline ON submission_tasks(status, deadline_at);
