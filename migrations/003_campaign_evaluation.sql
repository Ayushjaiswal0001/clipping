ALTER TABLE campaigns ADD COLUMN discovery_platform_filter TEXT;

ALTER TABLE campaigns ADD COLUMN eligibility_status TEXT NOT NULL DEFAULT 'UNKNOWN'
    CHECK (eligibility_status IN ('ELIGIBLE', 'INELIGIBLE', 'UNKNOWN'));

ALTER TABLE campaigns ADD COLUMN profitability_components_json TEXT NOT NULL DEFAULT '{}';

UPDATE campaigns
SET allowed_platforms_json = '[]', discovery_platform_filter = 'instagram'
WHERE platform = 'content-rewards'
  AND discovery_method = 'public-discover-html';
