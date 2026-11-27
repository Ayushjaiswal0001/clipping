-- Preserve the public campaign page separately from long-form source material URLs.
ALTER TABLE campaigns ADD COLUMN campaign_url TEXT;
ALTER TABLE campaigns ADD COLUMN discovery_method TEXT;
