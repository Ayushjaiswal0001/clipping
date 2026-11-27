"""Conservative Instagram eligibility evaluation from known campaign facts."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class EligibilityStatus(StrEnum):
    ELIGIBLE = "ELIGIBLE"
    INELIGIBLE = "INELIGIBLE"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True, slots=True)
class EligibilityResult:
    status: EligibilityStatus
    reasons: tuple[str, ...]
    missing_fields: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class CampaignEligibilityEvidence:
    """Evidence needed before this creator may treat a campaign as eligible."""

    instagram_allowed: bool | None
    campaign_accepting: bool | None
    deadline_expired: bool | None
    creator_age_eligible: bool | None
    account_connected_and_verified: bool | None
    account_type_supported: bool | None
    account_country_eligible: bool | None
    campaign_requirements_met: bool | None
    source_rights_authorized: bool | None
    campaign_joined: bool | None


def evaluate_campaign_eligibility(evidence: CampaignEligibilityEvidence) -> EligibilityResult:
    """Return eligible only when every campaign, account, and rights gate is proven."""
    excluded = (
        (evidence.instagram_allowed is False, "Campaign does not permit Instagram."),
        (evidence.campaign_accepting is False, "Campaign is not accepting clips."),
        (evidence.deadline_expired is True, "Campaign deadline has passed."),
        (evidence.creator_age_eligible is False, "Creator age requirement is not met."),
        (
            evidence.account_connected_and_verified is False,
            "Instagram account is not connected and verified in Content Rewards.",
        ),
        (evidence.account_type_supported is False, "Instagram account type is not supported."),
        (evidence.account_country_eligible is False, "Account country is not eligible."),
        (evidence.campaign_requirements_met is False, "Campaign requirements are not met."),
        (evidence.source_rights_authorized is False, "Source rights do not authorize this use."),
        (evidence.campaign_joined is False, "Campaign enrollment has not been approved."),
    )
    reasons = tuple(reason for rejected, reason in excluded if rejected)
    if reasons:
        return EligibilityResult(EligibilityStatus.INELIGIBLE, reasons)

    missing = tuple(
        field_name
        for field_name in (
            "instagram_allowed",
            "campaign_accepting",
            "deadline_expired",
            "creator_age_eligible",
            "account_connected_and_verified",
            "account_type_supported",
            "account_country_eligible",
            "campaign_requirements_met",
            "source_rights_authorized",
            "campaign_joined",
        )
        if getattr(evidence, field_name) is None
    )
    if missing:
        return EligibilityResult(
            EligibilityStatus.UNKNOWN,
            ("Eligibility is not established; missing evidence: " + ", ".join(missing) + ".",),
            missing,
        )
    return EligibilityResult(
        EligibilityStatus.ELIGIBLE,
        ("All required campaign, account, geography, enrollment, and rights facts are verified.",),
    )


def evaluate_instagram_eligibility(
    *,
    allowed_platforms: tuple[str, ...] | None,
    account_authorized: bool | None,
    geography_allowed: bool | None,
    source_rights_verified: bool | None,
) -> EligibilityResult:
    """Return unknown when a required fact has not been verified."""
    if allowed_platforms is not None and "instagram" not in allowed_platforms:
        return EligibilityResult(
            EligibilityStatus.INELIGIBLE, ("Instagram is not listed for this campaign.",)
        )
    if account_authorized is False:
        return EligibilityResult(
            EligibilityStatus.INELIGIBLE, ("Instagram account is not authorized.",)
        )
    if geography_allowed is False:
        return EligibilityResult(
            EligibilityStatus.INELIGIBLE, ("Account geography is not eligible.",)
        )
    if source_rights_verified is False:
        return EligibilityResult(EligibilityStatus.INELIGIBLE, ("Source rights are not verified.",))

    missing: list[str] = []
    if allowed_platforms is None:
        missing.append("campaign platform requirements")
    if account_authorized is None:
        missing.append("Instagram account authorization")
    if geography_allowed is None:
        missing.append("geographic eligibility")
    if source_rights_verified is None:
        missing.append("source rights")
    if missing:
        return EligibilityResult(
            EligibilityStatus.UNKNOWN,
            ("Unverified: " + ", ".join(missing) + ".",),
        )
    return EligibilityResult(EligibilityStatus.ELIGIBLE, ("All required facts are verified.",))
