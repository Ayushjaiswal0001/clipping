"""Campaign discovery orchestration and idempotent database storage."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime

from clipforge.campaigns.base import AdapterResult, AdapterStatus, CampaignData
from clipforge.campaigns.eligibility import evaluate_instagram_eligibility
from clipforge.campaigns.registry import CampaignRegistry
from clipforge.campaigns.scoring import score_campaign
from clipforge.db import Database


def discover_and_store(
    registry: CampaignRegistry,
    database: Database,
    *,
    adapter_name: str,
    publishing_platform: str,
    dry_run: bool = False,
) -> tuple[AdapterResult[list[CampaignData]], int]:
    """Discover live records; dry-run returns them without changing the database."""
    adapter = registry.get(adapter_name)
    result = adapter.discover_campaigns(platform=publishing_platform)
    if result.status is not AdapterStatus.OK or result.value is None or dry_run:
        return result, 0
    return result, _upsert_campaigns(database, result.value, adapter_name=adapter_name)


def _upsert_campaigns(
    database: Database,
    campaigns: list[CampaignData],
    *,
    adapter_name: str,
) -> int:
    connection = database.connect()
    verified_at = datetime.now(UTC).isoformat(timespec="seconds")
    try:
        for campaign in campaigns:
            eligibility = evaluate_instagram_eligibility(
                allowed_platforms=campaign.allowed_platforms,
                account_authorized=None,
                geography_allowed=None,
                source_rights_verified=None,
            )
            profitability = score_campaign({})
            connection.execute(
                """
                INSERT INTO campaigns (
                    id, platform, external_campaign_id, name, description, category,
                    source_url, reward_type, reward_rate, reward_currency, maximum_reward,
                    allowed_platforms_json, restrictions_json, terms_url,
                    campaign_url, discovery_method,
                    geographic_restrictions_json, account_restrictions_json,
                    rights_verification_status, last_verified_at, lifecycle_status,
                    discovery_platform_filter, eligibility_status, profitability_score,
                    profitability_components_json
                ) VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                    'UNKNOWN', ?, 'DISCOVERED', ?, ?, ?, ?
                )
                ON CONFLICT(platform, external_campaign_id) DO UPDATE SET
                    name = excluded.name,
                    reward_type = COALESCE(excluded.reward_type, campaigns.reward_type),
                    reward_rate = COALESCE(excluded.reward_rate, campaigns.reward_rate),
                    reward_currency = COALESCE(excluded.reward_currency, campaigns.reward_currency),
                    maximum_reward = COALESCE(excluded.maximum_reward, campaigns.maximum_reward),
                    allowed_platforms_json = CASE
                        WHEN excluded.allowed_platforms_json = '[]'
                        THEN campaigns.allowed_platforms_json
                        ELSE excluded.allowed_platforms_json
                    END,
                    eligibility_status = CASE
                        WHEN campaigns.eligibility_status = 'UNKNOWN'
                        THEN excluded.eligibility_status
                        ELSE campaigns.eligibility_status
                    END,
                    profitability_score = COALESCE(
                        campaigns.profitability_score, excluded.profitability_score
                    ),
                    profitability_components_json = CASE
                        WHEN campaigns.profitability_components_json = '{}'
                        THEN excluded.profitability_components_json
                        ELSE campaigns.profitability_components_json
                    END,
                    terms_url = COALESCE(excluded.terms_url, campaigns.terms_url),
                    campaign_url = excluded.campaign_url,
                    discovery_method = excluded.discovery_method,
                    discovery_platform_filter = excluded.discovery_platform_filter,
                    last_verified_at = excluded.last_verified_at,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    str(uuid.uuid4()),
                    adapter_name,
                    campaign.external_campaign_id,
                    campaign.name,
                    campaign.description or "",
                    campaign.category,
                    None,
                    campaign.reward_type,
                    campaign.reward_rate,
                    campaign.reward_currency,
                    campaign.maximum_reward,
                    json.dumps(campaign.allowed_platforms or []),
                    json.dumps({"status": "UNKNOWN"}),
                    campaign.terms_url,
                    campaign.url,
                    "public-discover-html",
                    json.dumps({"status": "UNKNOWN"}),
                    json.dumps({"status": "UNKNOWN"}),
                    verified_at,
                    campaign.discovery_platform_filter,
                    eligibility.status.value,
                    profitability.score,
                    json.dumps(profitability.components),
                ),
            )
        connection.commit()
        return len(campaigns)
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
