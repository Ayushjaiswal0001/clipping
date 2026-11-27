"""Campaign and provider facts with explicit evidence provenance."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from clipforge.campaigns.base import CampaignDetails
from clipforge.campaigns.eligibility import (
    CampaignEligibilityEvidence,
    evaluate_campaign_eligibility,
)
from clipforge.campaigns.monitoring import parse_utc_datetime
from clipforge.db import Database

CONTENT_REWARDS_TERMS_URL = "https://contentrewards.com/terms"
CONTENT_REWARDS_SUBMISSION_HELP_URL = (
    "https://help.contentrewards.com/en/articles/15319814-submit-a-video"
)

_UNKNOWN_REASONS = {
    "campaign_deadline": "The public detail page does not show an exact expiry timestamp.",
    "campaign_specific_submission_window_minutes": (
        "Campaign-specific deadline text is hidden until joining."
    ),
    "currency_code": "The page shows a dollar symbol but no ISO currency code.",
    "eligible_account_country": "Account-country eligibility is not shown publicly.",
    "creator_requirements": "Campaign-specific requirements are hidden until joining.",
    "withdrawal_threshold": (
        "The current Creator Terms do not establish a campaign withdrawal threshold."
    ),
    "account_authorized": (
        "The target Instagram account is not connected and verified in Content Rewards."
    ),
    "account_country_eligible": "The target account's country eligibility has not been verified.",
    "source_material_rights": "Campaign assets and their license are only visible after joining.",
    "content_requirements": "Campaign-specific rules are hidden until joining.",
    "expected_eligible_views": "No evidence supports an expected view count for this account.",
    "direct_processing_cost": "No verified processing cost is configured for this campaign.",
    "payout_reliability": "No independently verified payment-history data is available.",
    "content_suitability": "No authorized source assets have been reviewed for suitability.",
    "campaign_freshness_score": "The campaign has no exact expiry date or capacity forecast.",
}


def store_campaign_details(
    database: Database,
    campaign_id: str,
    details: CampaignDetails,
    *,
    terms_facts: dict[str, object] | None = None,
    evidence_url: str | None = None,
) -> int:
    """Persist observed and missing campaign facts without promoting eligibility."""
    observed_at = datetime.now(UTC).isoformat(timespec="seconds")
    evidence_url = evidence_url or details.url
    facts = dict(details.facts)
    for field in details.missing_fields:
        facts.setdefault(field, None)
    facts.update(details.policy_facts)
    facts.update(terms_facts or {})

    connection = database.connect()
    try:
        connection.execute("BEGIN")
        exists = connection.execute("SELECT 1 FROM campaigns WHERE id = ?", (campaign_id,))
        if exists.fetchone() is None:
            raise ValueError("Campaign must be stored before its details can be recorded")

        _upsert_fact(
            connection,
            campaign_id=campaign_id,
            fact_key="campaign_name",
            value=details.name,
            status="OBSERVED",
            evidence_url=evidence_url,
            observed_at=observed_at,
            notes=None,
        )
        for fact_key, value in facts.items():
            status = (
                "JOIN_REQUIRED"
                if value == "JOIN_REQUIRED"
                else "UNKNOWN"
                if value is None
                else "OBSERVED"
            )
            if isinstance(value, dict) and "value" in value and "status" in value:
                status = str(value["status"])
                value = value["value"]
            reason_key = fact_key.rsplit(".", 1)[-1]
            notes = (
                _UNKNOWN_REASONS.get(fact_key) or _UNKNOWN_REASONS.get(reason_key)
                if status == "UNKNOWN"
                else None
            )
            fact_evidence_url = (
                CONTENT_REWARDS_TERMS_URL
                if fact_key.startswith("terms.")
                else CONTENT_REWARDS_SUBMISSION_HELP_URL
                if fact_key.startswith("submission.")
                else evidence_url
            )
            _upsert_fact(
                connection,
                campaign_id=campaign_id,
                fact_key=fact_key,
                value=value,
                status=status,
                evidence_url=fact_evidence_url,
                observed_at=observed_at,
                notes=notes,
            )

        platforms = details.facts.get("allowed_platforms")
        platform_rewards = details.facts.get("platform_rewards")
        instagram_terms = (
            platform_rewards.get("instagram") if isinstance(platform_rewards, dict) else None
        )
        description = details.description
        category = details.facts.get("category")
        accepting = details.facts.get("accepting_clips")
        reward_rate = None
        maximum_reward = None
        if isinstance(instagram_terms, dict):
            low = instagram_terms.get("rate_lower_bound")
            high = instagram_terms.get("rate_upper_bound")
            if low is not None and low == high:
                reward_rate = float(low)
            maximum_reward = instagram_terms.get("maximum_clip_payout")
        remaining_budget = details.facts.get("remaining_budget")
        submission_minutes = facts.get("terms.submission_window_minutes")
        submission_deadline = (
            f"PT{int(submission_minutes)}M" if isinstance(submission_minutes, int) else None
        )
        campaign_row = connection.execute(
            "SELECT deadline FROM campaigns WHERE id = ?", (campaign_id,)
        ).fetchone()
        deadline_expired = None
        if campaign_row is not None and campaign_row[0]:
            deadline = parse_utc_datetime(campaign_row[0])
            if deadline is not None:
                deadline_expired = deadline <= datetime.now(UTC)
        allowed_platforms = details.facts.get("allowed_platforms")
        instagram_allowed = (
            "instagram" in allowed_platforms if isinstance(allowed_platforms, list) else None
        )
        accepting = details.facts.get("accepting_clips")
        eligibility = evaluate_campaign_eligibility(
            CampaignEligibilityEvidence(
                instagram_allowed=instagram_allowed,
                campaign_accepting=accepting if isinstance(accepting, bool) else None,
                deadline_expired=deadline_expired,
                creator_age_eligible=None,
                account_connected_and_verified=None,
                account_type_supported=None,
                account_country_eligible=None,
                campaign_requirements_met=None,
                source_rights_authorized=None,
                campaign_joined=None,
            )
        )
        _upsert_fact(
            connection,
            campaign_id=campaign_id,
            fact_key="eligibility_evaluation",
            value={
                "status": eligibility.status.value,
                "reasons": eligibility.reasons,
                "missing_fields": eligibility.missing_fields,
            },
            status="OBSERVED",
            evidence_url=evidence_url,
            observed_at=observed_at,
            notes="Computed from the listed campaign facts and unresolved creator/account facts.",
        )
        connection.execute(
            """UPDATE campaigns SET
                name = ?,
                description = COALESCE(?, ''),
                category = ?,
                allowed_platforms_json = CASE
                    WHEN ? IS NULL THEN allowed_platforms_json ELSE ?
                END,
                reward_type = ?,
                reward_rate = ?,
                maximum_reward = ?,
                remaining_budget = ?,
                submission_deadline = CASE
                    WHEN ? IS NULL THEN submission_deadline ELSE ?
                END,
                accepting_clips = ?,
                eligibility_status = ?,
                campaign_url = ?,
                last_verified_at = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?""",
            (
                details.name,
                description,
                category,
                json.dumps(platforms) if isinstance(platforms, list) else None,
                json.dumps(platforms) if isinstance(platforms, list) else None,
                details.facts.get("reward_type"),
                reward_rate,
                maximum_reward,
                remaining_budget,
                submission_deadline,
                submission_deadline,
                int(accepting) if isinstance(accepting, bool) else None,
                eligibility.status.value,
                details.url,
                observed_at,
                campaign_id,
            ),
        )
        connection.commit()
        return len(facts) + 1
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def _upsert_fact(
    connection,
    *,
    campaign_id: str,
    fact_key: str,
    value: object,
    status: str,
    evidence_url: str,
    observed_at: str,
    notes: str | None,
) -> None:
    value_json = (
        None if value is None or status in {"UNKNOWN", "JOIN_REQUIRED"} else json.dumps(value)
    )
    connection.execute(
        """INSERT INTO campaign_evidence (
            campaign_id, fact_key, value_json, status, evidence_url, observed_at, notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(campaign_id, fact_key) DO UPDATE SET
            value_json = excluded.value_json,
            status = excluded.status,
            evidence_url = excluded.evidence_url,
            observed_at = excluded.observed_at,
            notes = excluded.notes""",
        (campaign_id, fact_key, value_json, status, evidence_url, observed_at, notes),
    )
