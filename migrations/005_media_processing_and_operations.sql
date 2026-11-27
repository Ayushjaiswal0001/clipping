-- Locally owned assets and operational records. OAuth tokens are stored only as ciphertext.
CREATE TABLE IF NOT EXISTS ingested_sources (
    id TEXT PRIMARY KEY,
    sha256 TEXT NOT NULL UNIQUE,
    original_name TEXT NOT NULL,
    storage_path TEXT NOT NULL,
    media_type TEXT NOT NULL,
    file_size_bytes INTEGER NOT NULL CHECK (file_size_bytes >= 0),
    duration_seconds REAL NOT NULL CHECK (duration_seconds > 0),
    width INTEGER NOT NULL CHECK (width > 0),
    height INTEGER NOT NULL CHECK (height > 0),
    has_audio INTEGER NOT NULL CHECK (has_audio IN (0, 1)),
    authorization_status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (authorization_status IN ('PENDING', 'AUTHORIZED', 'BLOCKED')),
    authorization_evidence TEXT,
    source_kind TEXT NOT NULL DEFAULT 'USER_PROVIDED'
        CHECK (source_kind IN ('USER_PROVIDED', 'CAMPAIGN_PROVIDED', 'AUTHORIZED_URL')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS transcripts (
    id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL REFERENCES ingested_sources(id) ON DELETE CASCADE,
    language TEXT,
    model_name TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('COMPLETE', 'PARTIAL', 'FAILED')),
    segments_json TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (source_id, model_name)
);

CREATE TABLE IF NOT EXISTS scenes (
    id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL REFERENCES ingested_sources(id) ON DELETE CASCADE,
    start_seconds REAL NOT NULL CHECK (start_seconds >= 0),
    end_seconds REAL NOT NULL CHECK (end_seconds > start_seconds),
    detection_method TEXT NOT NULL,
    confidence REAL CHECK (confidence BETWEEN 0 AND 1),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (source_id, start_seconds, end_seconds, detection_method)
);

CREATE TABLE IF NOT EXISTS clip_candidates (
    id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL REFERENCES ingested_sources(id) ON DELETE CASCADE,
    start_seconds REAL NOT NULL CHECK (start_seconds >= 0),
    end_seconds REAL NOT NULL CHECK (end_seconds > start_seconds),
    transcript_text TEXT NOT NULL,
    score REAL CHECK (score BETWEEN 0 AND 100),
    score_components_json TEXT NOT NULL,
    quality_status TEXT NOT NULL DEFAULT 'NEEDS_REVIEW'
        CHECK (quality_status IN ('NEEDS_REVIEW', 'READY', 'REJECTED')),
    rejection_reasons_json TEXT NOT NULL DEFAULT '[]',
    preset_name TEXT NOT NULL DEFAULT 'general',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (source_id, start_seconds, end_seconds)
);

CREATE TABLE IF NOT EXISTS render_jobs (
    id TEXT PRIMARY KEY,
    candidate_id TEXT NOT NULL REFERENCES clip_candidates(id) ON DELETE RESTRICT,
    status TEXT NOT NULL DEFAULT 'QUEUED'
        CHECK (status IN ('QUEUED', 'RUNNING', 'SUCCEEDED', 'FAILED', 'ACTION_REQUIRED')),
    output_path TEXT,
    error_code TEXT,
    error_summary TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS rendered_assets (
    id TEXT PRIMARY KEY,
    render_job_id TEXT NOT NULL UNIQUE REFERENCES render_jobs(id) ON DELETE CASCADE,
    storage_path TEXT NOT NULL,
    sha256 TEXT NOT NULL UNIQUE,
    file_size_bytes INTEGER NOT NULL CHECK (file_size_bytes > 0),
    width INTEGER NOT NULL,
    height INTEGER NOT NULL,
    duration_seconds REAL NOT NULL,
    video_codec TEXT NOT NULL,
    audio_codec TEXT NOT NULL,
    frame_rate REAL NOT NULL,
    subtitle_burned_in INTEGER NOT NULL CHECK (subtitle_burned_in IN (0, 1)),
    validated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS oauth_states (
    state_hash TEXT PRIMARY KEY,
    redirect_uri TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    consumed_at TEXT
);

CREATE TABLE IF NOT EXISTS oauth_credentials (
    id TEXT PRIMARY KEY,
    provider TEXT NOT NULL,
    external_account_id TEXT NOT NULL,
    username TEXT NOT NULL,
    token_ciphertext TEXT NOT NULL,
    encryption_key_id TEXT NOT NULL,
    granted_scopes_json TEXT NOT NULL,
    token_type TEXT NOT NULL,
    expires_at TEXT,
    status TEXT NOT NULL CHECK (status IN ('AUTHORIZED', 'EXPIRED', 'REVOKED')),
    verified_at TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (provider, external_account_id)
);

CREATE TABLE IF NOT EXISTS instagram_publications (
    id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES instagram_accounts(id) ON DELETE RESTRICT,
    campaign_id TEXT NOT NULL REFERENCES campaigns(id) ON DELETE RESTRICT,
    candidate_id TEXT NOT NULL REFERENCES clip_candidates(id) ON DELETE RESTRICT,
    rendered_asset_id TEXT NOT NULL REFERENCES rendered_assets(id) ON DELETE RESTRICT,
    idempotency_key TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL CHECK (status IN ('DRY_RUN', 'QUEUED', 'CONTAINER_CREATED',
        'PROCESSING', 'PUBLISHING', 'PUBLISHED', 'FAILED', 'ACTION_REQUIRED')),
    container_id TEXT,
    media_id TEXT UNIQUE,
    permalink TEXT UNIQUE,
    published_at TEXT,
    last_error_code TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (campaign_id, rendered_asset_id)
);

CREATE TABLE IF NOT EXISTS publishing_events (
    id TEXT PRIMARY KEY,
    publication_id TEXT NOT NULL REFERENCES instagram_publications(id) ON DELETE CASCADE,
    event_type TEXT NOT NULL,
    status TEXT NOT NULL,
    evidence_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS usage_quotas (
    quota_key TEXT PRIMARY KEY,
    limit_value REAL NOT NULL CHECK (limit_value >= 0),
    period TEXT NOT NULL CHECK (period IN ('DAILY', 'MONTHLY', 'LIFETIME')),
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS usage_events (
    id TEXT PRIMARY KEY,
    idempotency_key TEXT NOT NULL UNIQUE,
    event_type TEXT NOT NULL,
    quantity REAL NOT NULL CHECK (quantity >= 0),
    unit TEXT NOT NULL,
    entity_id TEXT,
    occurred_at TEXT NOT NULL,
    evidence TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS job_locks (
    lock_key TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    acquired_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notifications (
    id TEXT PRIMARY KEY,
    severity TEXT NOT NULL CHECK (severity IN ('INFO', 'WARNING', 'ERROR', 'URGENT')),
    category TEXT NOT NULL,
    message TEXT NOT NULL,
    entity_id TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    acknowledged_at TEXT
);

ALTER TABLE reward_ledger ADD COLUMN idempotency_key TEXT;
CREATE UNIQUE INDEX IF NOT EXISTS uq_reward_ledger_idempotency
    ON reward_ledger(idempotency_key) WHERE idempotency_key IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_post_metrics_snapshot
    ON post_metrics(post_id, captured_at);

INSERT OR IGNORE INTO usage_quotas (quota_key, limit_value, period) VALUES
    ('source_duration_seconds', 7200, 'DAILY'),
    ('render_duration_seconds', 1800, 'DAILY'),
    ('remote_api_requests', 300, 'DAILY'),
    ('storage_bytes_added', 5368709120, 'LIFETIME'),
    ('concurrent_jobs', 1, 'LIFETIME');

INSERT OR IGNORE INTO system_settings (key, value_json) VALUES
    ('global_kill_switch', 'true');

CREATE INDEX IF NOT EXISTS idx_sources_authorization ON ingested_sources(authorization_status);
CREATE INDEX IF NOT EXISTS idx_transcripts_source ON transcripts(source_id, created_at);
CREATE INDEX IF NOT EXISTS idx_scenes_source ON scenes(source_id, start_seconds);
CREATE INDEX IF NOT EXISTS idx_candidates_rank ON clip_candidates(quality_status, score DESC);
CREATE INDEX IF NOT EXISTS idx_render_jobs_status ON render_jobs(status, created_at);
CREATE UNIQUE INDEX IF NOT EXISTS uq_render_jobs_candidate ON render_jobs(candidate_id);
CREATE INDEX IF NOT EXISTS idx_usage_events_type_time ON usage_events(event_type, occurred_at);
CREATE INDEX IF NOT EXISTS idx_locks_expiry ON job_locks(expires_at);
CREATE INDEX IF NOT EXISTS idx_notifications_open ON notifications(acknowledged_at, severity);
CREATE INDEX IF NOT EXISTS idx_publications_status ON instagram_publications(status, updated_at);
