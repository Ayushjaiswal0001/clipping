ALTER TABLE ingested_sources ADD COLUMN storage_backend TEXT NOT NULL DEFAULT 'local'
    CHECK (storage_backend IN ('local', 'r2'));
ALTER TABLE ingested_sources ADD COLUMN storage_key TEXT;
ALTER TABLE rendered_assets ADD COLUMN storage_backend TEXT NOT NULL DEFAULT 'local'
    CHECK (storage_backend IN ('local', 'r2'));
ALTER TABLE rendered_assets ADD COLUMN storage_key TEXT;

CREATE INDEX IF NOT EXISTS idx_ingested_sources_storage ON ingested_sources(storage_backend, storage_key);
CREATE INDEX IF NOT EXISTS idx_rendered_assets_storage ON rendered_assets(storage_backend, storage_key);
