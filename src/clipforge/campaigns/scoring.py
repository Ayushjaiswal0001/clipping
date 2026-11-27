"""Campaign score calculation that preserves unknown inputs instead of guessing."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from math import isfinite

WEIGHTS = {
    "reward_potential": 0.30,
    "eligibility": 0.20,
    "payout_reliability": 0.20,
    "content_suitability": 0.15,
    "freshness": 0.15,
}


@dataclass(frozen=True, slots=True)
class ScoreResult:
    score: float | None
    components: dict[str, float | None]
    missing_inputs: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RankedCampaign:
    campaign_id: str
    score: float | None
    rank: int | None


@dataclass(frozen=True, slots=True)
class FinancialEvidence:
    reward_rate_per_thousand: float | None
    expected_eligible_views: int | None
    maximum_clip_payout: float | None
    remaining_budget: float | None
    minimum_clip_payout: float | None
    creator_fee_rate: float | None
    direct_processing_cost: float | None
    currency_code: str | None
    rate_is_upper_bound_only: bool = False


@dataclass(frozen=True, slots=True)
class FinancialEstimate:
    gross_reward: float | None
    creator_fee: float | None
    processing_cost: float | None
    net_reward: float | None
    currency_code: str | None
    missing_inputs: tuple[str, ...]


def estimate_net_reward(evidence: FinancialEvidence) -> FinancialEstimate:
    """Return an estimate only with complete, currency-safe financial evidence."""
    missing: list[str] = []
    fields = (
        ("reward_rate_per_thousand", evidence.reward_rate_per_thousand),
        ("expected_eligible_views", evidence.expected_eligible_views),
        ("maximum_clip_payout", evidence.maximum_clip_payout),
        ("remaining_budget", evidence.remaining_budget),
        ("minimum_clip_payout", evidence.minimum_clip_payout),
        ("creator_fee_rate", evidence.creator_fee_rate),
        ("direct_processing_cost", evidence.direct_processing_cost),
        ("currency_code", evidence.currency_code),
    )
    for name, value in fields:
        if value is None:
            missing.append(name)
    if evidence.rate_is_upper_bound_only:
        missing.append("verified_base_reward_rate")
    if evidence.currency_code is not None and not re.fullmatch(r"[A-Z]{3}", evidence.currency_code):
        raise ValueError("currency_code must be an ISO-style 3-letter uppercase code")
    for name, value in fields[:-1]:
        if isinstance(value, bool):
            raise ValueError(f"{name} must be numeric, not boolean")
        if value is not None and (not isfinite(float(value)) or value < 0):
            raise ValueError(f"{name} must be a finite nonnegative number")
    if evidence.expected_eligible_views is not None and not isinstance(
        evidence.expected_eligible_views, int
    ):
        raise ValueError("expected_eligible_views must be an integer")
    if evidence.creator_fee_rate is not None and evidence.creator_fee_rate > 1:
        raise ValueError("creator_fee_rate must be between 0 and 1")
    if missing:
        return FinancialEstimate(None, None, None, None, evidence.currency_code, tuple(missing))

    gross = min(
        evidence.reward_rate_per_thousand * evidence.expected_eligible_views / 1000,
        evidence.maximum_clip_payout,
        evidence.remaining_budget,
    )
    gross = round(gross, 6)
    if gross < evidence.minimum_clip_payout:
        fee = 0.0
        net = 0.0
    else:
        fee = round(gross * evidence.creator_fee_rate, 6)
        net = round(gross - fee - evidence.direct_processing_cost, 6)
    return FinancialEstimate(
        gross_reward=gross,
        creator_fee=fee,
        processing_cost=evidence.direct_processing_cost,
        net_reward=net,
        currency_code=evidence.currency_code,
        missing_inputs=(),
    )


def score_campaign(components: dict[str, float | None]) -> ScoreResult:
    """Score only when every weighted input is known and normalized to 0–100."""
    normalized = {name: components.get(name) for name in WEIGHTS}
    invalid = [
        name
        for name, value in normalized.items()
        if value is not None
        and (isinstance(value, bool) or not isfinite(value) or not 0 <= value <= 100)
    ]
    if invalid:
        raise ValueError("Score components must be between 0 and 100: " + ", ".join(invalid))
    missing = tuple(name for name, value in normalized.items() if value is None)
    if missing:
        return ScoreResult(score=None, components=normalized, missing_inputs=missing)
    score = sum(normalized[name] * weight for name, weight in WEIGHTS.items())
    return ScoreResult(score=round(score, 2), components=normalized, missing_inputs=())


def rank_campaigns(
    campaigns: Iterable[tuple[str, float | None]],
) -> list[RankedCampaign]:
    """Sort known scores first; leave campaigns with unknown scores unranked."""
    items = list(campaigns)
    for external_id, score in items:
        if score is not None and (
            isinstance(score, bool) or not isfinite(score) or not 0 <= score <= 100
        ):
            raise ValueError(f"Campaign score for {external_id} must be between 0 and 100")
    ordered = sorted(
        items,
        key=lambda item: (item[1] is None, -(item[1] or 0), item[0]),
    )
    rank = 0
    result: list[RankedCampaign] = []
    for external_id, score in ordered:
        campaign_rank = None
        if score is not None:
            rank += 1
            campaign_rank = rank
        result.append(RankedCampaign(campaign_id=external_id, score=score, rank=campaign_rank))
    return result
