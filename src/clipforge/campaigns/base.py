"""Campaign adapter contracts and normalized discovery records."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class AdapterStatus(StrEnum):
    OK = "OK"
    NOT_SUPPORTED = "NOT_SUPPORTED"
    ACTION_REQUIRED = "ACTION_REQUIRED"
    BLOCKED = "BLOCKED"
    NOT_FOUND = "NOT_FOUND"
    TEMPORARY_FAILURE = "TEMPORARY_FAILURE"
    INVALID_RESPONSE = "INVALID_RESPONSE"


@dataclass(frozen=True, slots=True)
class AdapterResult[T]:
    status: AdapterStatus
    value: T | None = None
    message: str = ""
    evidence_url: str | None = None


@dataclass(frozen=True, slots=True)
class CampaignData:
    """Fields directly observed on a campaign's public listing page."""

    external_campaign_id: str
    name: str
    url: str
    allowed_platforms: tuple[str, ...] | None = None
    discovery_platform_filter: str | None = None
    reward_type: str | None = None
    reward_rate: float | None = None
    reward_currency: str | None = None
    maximum_reward: float | None = None
    description: str | None = None
    category: str | None = None
    terms_url: str | None = None
    evidence_note: str = field(default="Public listing fields only; terms and rights need review.")


@dataclass(frozen=True, slots=True)
class CampaignDetails:
    external_campaign_id: str
    name: str
    url: str
    description: str | None
    visible_text: str
    facts: dict[str, object] = field(default_factory=dict)
    missing_fields: tuple[str, ...] = ()
    policy_facts: dict[str, object] = field(default_factory=dict)


class CampaignAdapter:
    """Common adapter surface; unsupported operations return explicit statuses."""

    platform = "unknown"

    def discover_campaigns(self, *, platform: str) -> AdapterResult[list[CampaignData]]:
        return AdapterResult(
            AdapterStatus.NOT_SUPPORTED, message="Campaign discovery is unsupported."
        )

    def get_campaign_details(self, external_campaign_id: str) -> AdapterResult[CampaignDetails]:
        return AdapterResult(
            AdapterStatus.NOT_SUPPORTED, message="Campaign details are unsupported."
        )

    def check_campaign_eligibility(
        self, campaign: CampaignData, *, account_username: str
    ) -> AdapterResult[dict[str, str]]:
        return AdapterResult(
            AdapterStatus.NOT_SUPPORTED,
            message="Account eligibility is not available through this adapter.",
        )

    def get_source_material(self, campaign: CampaignData) -> AdapterResult[str]:
        return AdapterResult(
            AdapterStatus.NOT_SUPPORTED,
            message="Source assets are not available through this adapter.",
        )

    def validate_campaign_rules(self, campaign: CampaignData) -> AdapterResult[dict[str, str]]:
        return AdapterResult(
            AdapterStatus.NOT_SUPPORTED,
            message="Campaign rule validation is unsupported.",
        )

    def submit_published_post(self, campaign: CampaignData, *, post_url: str) -> AdapterResult[str]:
        return AdapterResult(
            AdapterStatus.NOT_SUPPORTED,
            message="Campaign submission is unsupported.",
        )

    def retrieve_campaign_metrics(self, external_campaign_id: str) -> AdapterResult[dict[str, int]]:
        return AdapterResult(
            AdapterStatus.NOT_SUPPORTED,
            message="Campaign metrics are unsupported.",
        )

    def retrieve_reward_information(
        self, external_campaign_id: str
    ) -> AdapterResult[dict[str, str | float]]:
        return AdapterResult(
            AdapterStatus.NOT_SUPPORTED,
            message="Reward retrieval is unsupported.",
        )
