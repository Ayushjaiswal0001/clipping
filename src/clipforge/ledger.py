"""Evidence-aware reward ledger; estimated amounts never become payout confirmation."""

from __future__ import annotations

import math
import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import urlsplit

from clipforge.db import Database

LEDGER_STATES = {"ESTIMATED", "APPROVED", "PAYABLE", "PAID", "DISPUTED", "REJECTED"}
_TRANSITIONS = {
    "ESTIMATED": {"APPROVED", "REJECTED", "DISPUTED"},
    "APPROVED": {"PAYABLE", "DISPUTED", "REJECTED"},
    "PAYABLE": {"PAID", "DISPUTED", "REJECTED"},
    "PAID": {"DISPUTED"},
    "DISPUTED": {"APPROVED", "PAYABLE", "PAID", "REJECTED"},
    "REJECTED": set(),
}


@dataclass(frozen=True, slots=True)
class LedgerEntry:
    entry_id: str
    campaign_id: str
    post_id: str | None
    amount: float
    currency: str
    status: str
    evidence_source: str
    external_reference: str | None


@dataclass(frozen=True, slots=True)
class RevenueReport:
    estimated: dict[str, float]
    approved: dict[str, float]
    payable: dict[str, float]
    paid: dict[str, float]
    disputed: dict[str, float]
    rejected: dict[str, float]


def record_reward(
    database: Database,
    *,
    campaign_id: str,
    amount: float,
    currency: str,
    status: str,
    calculation_method: str,
    evidence_source: str,
    idempotency_key: str,
    post_id: str | None = None,
    external_reference: str | None = None,
) -> LedgerEntry:
    """Record one reward state with evidence provenance and a unique idempotency key."""
    if status not in LEDGER_STATES:
        raise ValueError("Unsupported reward ledger state")
    if not math.isfinite(amount) or amount < 0:
        raise ValueError("Reward amount must be finite and nonnegative")
    if not re.fullmatch(r"[A-Z]{3}", currency):
        raise ValueError("Currency must be an ISO-style three-letter uppercase code")
    if not all(value.strip() for value in (calculation_method, evidence_source, idempotency_key)):
        raise ValueError("Calculation method, evidence source and idempotency key are required")
    if status != "ESTIMATED" and not _is_https_url(evidence_source):
        raise ValueError("Provider-reported reward states require an HTTPS evidence URL")
    connection = database.connect()
    try:
        existing = connection.execute(
            "SELECT id, campaign_id, post_id, amount, currency, status, evidence_source, "
            "external_reference FROM reward_ledger WHERE idempotency_key = ?",
            (idempotency_key,),
        ).fetchone()
        if existing:
            return LedgerEntry(*existing)
        entry_id = str(uuid.uuid4())
        connection.execute(
            "INSERT INTO reward_ledger (id, campaign_id, post_id, reward_type, amount, "
            "currency, external_reference, calculation_method, evidence_source, status, "
            "idempotency_key) VALUES (?, ?, ?, 'CPM', ?, ?, ?, ?, ?, ?, ?)",
            (
                entry_id,
                campaign_id,
                post_id,
                amount,
                currency,
                external_reference,
                calculation_method,
                evidence_source,
                status,
                idempotency_key,
            ),
        )
        connection.commit()
        return LedgerEntry(
            entry_id,
            campaign_id,
            post_id,
            amount,
            currency,
            status,
            evidence_source,
            external_reference,
        )
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def transition_reward(
    database: Database,
    entry_id: str,
    *,
    target_status: str,
    evidence_url: str,
    external_reference: str | None = None,
    verified_at: datetime | None = None,
) -> None:
    """Advance ledger state only with an evidence URL; this records, not authenticates, claims."""
    if target_status not in LEDGER_STATES or target_status == "ESTIMATED":
        raise ValueError("A transition must target a provider-reported ledger state")
    if not _is_https_url(evidence_url):
        raise ValueError("Ledger state changes require an HTTPS evidence URL")
    if target_status == "PAID" and not external_reference:
        raise ValueError("PAID requires a provider payout reference")
    current_time = verified_at or datetime.now(UTC)
    if current_time.tzinfo is None or current_time.utcoffset() is None:
        raise ValueError("verified_at must include a timezone")
    connection = database.connect()
    try:
        row = connection.execute(
            "SELECT status FROM reward_ledger WHERE id = ?", (entry_id,)
        ).fetchone()
        if row is None:
            raise ValueError("Reward ledger entry was not found")
        if target_status not in _TRANSITIONS[row[0]]:
            raise ValueError(f"Invalid reward transition {row[0]} -> {target_status}")
        connection.execute(
            "UPDATE reward_ledger SET status = ?, evidence_source = ?, "
            "external_reference = COALESCE(?, external_reference), reconciled_at = ? "
            "WHERE id = ?",
            (
                target_status,
                evidence_url,
                external_reference,
                current_time.astimezone(UTC).isoformat(timespec="seconds"),
                entry_id,
            ),
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def revenue_report(database: Database) -> RevenueReport:
    """Aggregate ledger states by currency without presenting estimates as cash."""
    connection = database.connect()
    try:
        rows = connection.execute(
            "SELECT status, currency, SUM(amount) FROM reward_ledger GROUP BY status, currency"
        ).fetchall()
    finally:
        connection.close()
    totals: dict[str, dict[str, float]] = {status.lower(): {} for status in LEDGER_STATES}
    for status, currency, amount in rows:
        totals[status.lower()][currency] = round(float(amount), 2)
    return RevenueReport(**totals)


def _is_https_url(value: str) -> bool:
    parts = urlsplit(value)
    return (
        parts.scheme == "https"
        and bool(parts.hostname)
        and not parts.username
        and not parts.password
    )
