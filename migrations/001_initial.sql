-- Initial persistent state. Credentials are deliberately excluded from this schema.
CREATE TABLE IF NOT EXISTS campaigns (
    id TEXT PRIMARY KEY,
    platform TEXT NOT NULL,
    external_campaign_id TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    category TEXT,
    niche TEXT,
    source_url TEXT,
    reward_type TEXT,
    reward_rate REAL,
    reward_currency TEXT,
    maximum_reward REAL,
    minimum_views INTEGER,
    maximum_eligible_views INTEGER,
    deadline TEXT,
    remaining_budget REAL,
    allowed_platforms_json TEXT NOT NULL DEFAULT '[]',
    restrictions_json TEXT NOT NULL DEFAULT '{}',
    attribution_requirements TEXT,
    submission_deadline TEXT,
    geographic_restrictions_json TEXT NOT NULL DEFAULT '[]',
    account_restrictions_json TEXT NOT NULL DEFAULT '[]',
    payout_method TEXT,
    withdrawal_threshold REAL,
    terms_url TEXT,
    rights_verification_status TEXT NOT NULL DEFAULT 'UNKNOWN'
        CHECK (rights_verification_status IN ('UNKNOWN', 'PENDING', 'VERIFIED', 'REJECTED')),
    last_verified_at TEXT,
    profitability_score REAL CHECK (profitability_score BETWEEN 0 AND 100),
    lifecycle_status TEXT NOT NULL DEFAULT 'DISCOVERED'
        CHECK (lifecycle_status IN ('DISCOVERED', 'EVALUATING', 'ELIGIBLE', 'APPROVED', 'ACTIVE',
            'SUBMISSION_PENDING', 'COMPLETED', 'REJECTED', 'EXPIRED', 'SUSPENDED',
            'INELIGIBLE', 'PAUSED', 'FAILED', 'JOIN_REQUIRED')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (platform, external_campaign_id)
);

CREATE TABLE IF NOT EXISTS campaign_rules (
    id TEXT PRIMARY KEY,
    campaign_id TEXT NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    rule_type TEXT NOT NULL,
    rule_value TEXT NOT NULL,
    source_url TEXT,
    verified_at TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS source_assets (
    id TEXT PRIMARY KEY,
    campaign_id TEXT NOT NULL REFERENCES campaigns(id) ON DELETE RESTRICT,
    source_url TEXT NOT NULL,
    source_video_id TEXT,
    sha256 TEXT,
    media_type TEXT,
    file_size_bytes INTEGER CHECK (file_size_bytes IS NULL OR file_size_bytes >= 0),
    duration_seconds REAL CHECK (duration_seconds IS NULL OR duration_seconds >= 0),
    storage_asset_id TEXT,
    authorization_status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (authorization_status IN ('PENDING', 'AUTHORIZED', 'BLOCKED')),
    processing_status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (processing_status IN ('PENDING', 'DOWNLOADED', 'VALIDATED', 'PROCESSED', 'FAILED')),
    authorization_evidence TEXT,
    checksum_verified_at TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS clips (
    id TEXT PRIMARY KEY,
    campaign_id TEXT NOT NULL REFERENCES campaigns(id) ON DELETE RESTRICT,
    source_asset_id TEXT NOT NULL REFERENCES source_assets(id) ON DELETE RESTRICT,
    start_seconds REAL NOT NULL CHECK (start_seconds >= 0),
    end_seconds REAL NOT NULL CHECK (end_seconds > start_seconds),
    score REAL CHECK (score BETWEEN 0 AND 100),
    score_components_json TEXT NOT NULL DEFAULT '{}',
    preset_name TEXT,
    render_status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (render_status IN ('PENDING', 'RENDERING', 'READY', 'REJECTED', 'FAILED')),
    output_storage_asset_id TEXT,
    content_fingerprint TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (campaign_id, source_asset_id, start_seconds, end_seconds)
);

CREATE TABLE IF NOT EXISTS instagram_accounts (
    id TEXT PRIMARY KEY,
    external_user_id TEXT NOT NULL UNIQUE,
    username TEXT,
    account_type TEXT NOT NULL DEFAULT 'PROFESSIONAL',
    authorization_status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (authorization_status IN ('PENDING', 'AUTHORIZED', 'EXPIRED', 'REVOKED')),
    authorized_at TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS posts (
    id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES instagram_accounts(id) ON DELETE RESTRICT,
    campaign_id TEXT NOT NULL REFERENCES campaigns(id) ON DELETE RESTRICT,
    clip_id TEXT NOT NULL REFERENCES clips(id) ON DELETE RESTRICT,
    media_id TEXT UNIQUE,
    idempotency_key TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL DEFAULT 'QUEUED'
        CHECK (status IN ('QUEUED', 'VALIDATING', 'UPLOADING', 'PROCESSING', 'PUBLISHING',
            'PUBLISHED', 'VERIFIED', 'UPLOAD_FAILED', 'PROCESSING_FAILED', 'PUBLISH_FAILED',
            'AUTHORIZATION_FAILED', 'REJECTED')),
    scheduled_at TEXT,
    published_at TEXT,
    permalink TEXT,
    last_error TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS submissions (
    id TEXT PRIMARY KEY,
    campaign_id TEXT NOT NULL REFERENCES campaigns(id) ON DELETE RESTRICT,
    post_id TEXT NOT NULL REFERENCES posts(id) ON DELETE RESTRICT,
    external_reference TEXT,
    status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (status IN ('PENDING', 'SUBMITTED', 'ACCEPTED', 'REJECTED', 'ACTION_REQUIRED', 'FAILED')),
    submitted_at TEXT,
    response_evidence TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (campaign_id, post_id)
);

CREATE TABLE IF NOT EXISTS post_metrics (
    id TEXT PRIMARY KEY,
    post_id TEXT NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    captured_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    views INTEGER,
    reach INTEGER,
    likes INTEGER,
    comments INTEGER,
    shares INTEGER,
    saves INTEGER,
    engagement_rate REAL,
    evidence_source TEXT NOT NULL,
    raw_metrics_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS reward_ledger (
    id TEXT PRIMARY KEY,
    campaign_id TEXT NOT NULL REFERENCES campaigns(id) ON DELETE RESTRICT,
    post_id TEXT REFERENCES posts(id) ON DELETE RESTRICT,
    reward_type TEXT NOT NULL,
    amount REAL NOT NULL CHECK (amount >= 0),
    currency TEXT NOT NULL,
    external_reference TEXT,
    calculation_method TEXT NOT NULL,
    evidence_source TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('ESTIMATED', 'APPROVED', 'PAYABLE', 'PAID', 'DISPUTED', 'REJECTED')),
    reconciled_at TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS payout_transactions (
    id TEXT PRIMARY KEY,
    amount REAL NOT NULL CHECK (amount >= 0),
    currency TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('REQUESTED', 'AUTHORIZED', 'PROCESSING', 'COMPLETED', 'FAILED', 'CANCELLED')),
    external_reference TEXT,
    initiated_at TEXT,
    completed_at TEXT,
    authorized_by TEXT,
    evidence_source TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    job_type TEXT NOT NULL,
    entity_id TEXT,
    status TEXT NOT NULL DEFAULT 'QUEUED'
        CHECK (status IN ('QUEUED', 'RUNNING', 'RETRY_WAIT', 'SUCCEEDED', 'DEAD_LETTER', 'ACTION_REQUIRED')),
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    max_attempts INTEGER NOT NULL DEFAULT 5 CHECK (max_attempts > 0),
    idempotency_key TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    started_at TEXT,
    completed_at TEXT,
    last_error TEXT,
    next_attempt_at TEXT
);

CREATE TABLE IF NOT EXISTS approvals (
    id TEXT PRIMARY KEY,
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    action TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED', 'EXPIRED')),
    requested_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    resolved_at TEXT,
    resolved_by TEXT,
    evidence TEXT
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id TEXT PRIMARY KEY,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    entity_type TEXT,
    entity_id TEXT,
    outcome TEXT NOT NULL,
    details_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS model_registry (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    version TEXT NOT NULL,
    license_name TEXT,
    license_url TEXT,
    weights_sha256 TEXT,
    enabled INTEGER NOT NULL DEFAULT 0 CHECK (enabled IN (0, 1)),
    verified_at TEXT,
    notes TEXT,
    UNIQUE (name, version)
);

CREATE TABLE IF NOT EXISTS system_settings (
    key TEXT PRIMARY KEY,
    value_json TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS storage_assets (
    id TEXT PRIMARY KEY,
    asset_type TEXT NOT NULL,
    object_key TEXT NOT NULL UNIQUE,
    content_type TEXT,
    size_bytes INTEGER CHECK (size_bytes IS NULL OR size_bytes >= 0),
    sha256 TEXT,
    is_public INTEGER NOT NULL DEFAULT 0 CHECK (is_public IN (0, 1)),
    expires_at TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_campaigns_status ON campaigns(lifecycle_status);
CREATE INDEX IF NOT EXISTS idx_campaigns_deadline ON campaigns(deadline);
CREATE INDEX IF NOT EXISTS idx_sources_status ON source_assets(authorization_status, processing_status);
CREATE INDEX IF NOT EXISTS idx_clips_status ON clips(render_status);
CREATE INDEX IF NOT EXISTS idx_posts_status ON posts(status);
CREATE INDEX IF NOT EXISTS idx_posts_schedule ON posts(scheduled_at);
CREATE INDEX IF NOT EXISTS idx_submissions_status ON submissions(status);
CREATE INDEX IF NOT EXISTS idx_metrics_post_time ON post_metrics(post_id, captured_at);
CREATE INDEX IF NOT EXISTS idx_ledger_status ON reward_ledger(status);
CREATE INDEX IF NOT EXISTS idx_jobs_status_created ON jobs(status, created_at);
CREATE INDEX IF NOT EXISTS idx_audit_entity_time ON audit_logs(entity_type, entity_id, created_at);
