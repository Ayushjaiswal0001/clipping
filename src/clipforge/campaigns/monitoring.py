"""Campaign expiry and manual, deadline-aware submission task monitoring."""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

from clipforge.db import Database

_INSTAGRAM_POST_URL = re.compile(
    r"^https://(?:www\.)?instagram\.com/(?:reel|p)/[A-Za-z0-9_-]+/?(?:\?.*)?$",
    re.IGNORECASE,
)
_TERMINAL_CAMPAIGN_STATES = {"COMPLETED", "REJECTED", "SUSPENDED", "FAILED"}


@dataclass(frozen=True, slots=True)
class CampaignMonitorResult:
    campaign_id: str
    expiry_status: str
    lifecycle_status: str


@dataclass(frozen=True, slots=True)
class SubmissionTask:
    task_id: str
    campaign_id: str
    post_permalink: str
    published_at: datetime
    deadline_at: datetime
    status: str
    manual_evidence: str | None = None


def parse_utc_datetime(value: str | datetime) -> datetime | None:
    """Parse only unambiguous timezone-aware timestamps and normalize them to UTC."""
    parsed = value if isinstance(value, datetime) else _parse_iso(value)
    if parsed is None or parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed.astimezone(UTC)


def _parse_iso(value: str) -> datetime | None:
    try:
        return datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None


def normalize_instagram_permalink(value: str) -> str:
    """Canonicalize public Instagram post URLs for duplicate prevention."""
    if not _INSTAGRAM_POST_URL.fullmatch(value):
        raise ValueError("post_permalink must be a public Instagram Reel or post URL")
    parsed = urlsplit(value)
    host = "www.instagram.com"
    path = parsed.path.rstrip("/") + "/"
    return f"https://{host}{path}"


def monitor_campaign_expiry(
    database: Database,
    *,
    now: datetime | None = None,
    stale_after: timedelta = timedelta(hours=24),
    terms_stale_after: timedelta = timedelta(days=30),
) -> list[CampaignMonitorResult]:
    """Expire only from a known timestamp; stale or absent deadlines stay unknown."""
    current = parse_utc_datetime(now or datetime.now(UTC))
    if current is None:
        raise ValueError("now must include a timezone")
    observed_at = current.isoformat(timespec="seconds")
    connection = database.connect()
    results: list[CampaignMonitorResult] = []
    try:
        connection.execute("BEGIN")
        rows = connection.execute(
            "SELECT id, deadline, last_verified_at, lifecycle_status, accepting_clips "
            "FROM campaigns"
        ).fetchall()
        for row in rows:
            campaign_id, raw_deadline, raw_verified, lifecycle, accepting = row
            deadline = parse_utc_datetime(raw_deadline) if raw_deadline else None
            last_verified = parse_utc_datetime(raw_verified) if raw_verified else None
            if deadline is not None and deadline <= current:
                expiry_status = "EXPIRED"
            elif last_verified is None:
                expiry_status = "UNKNOWN"
            elif current - last_verified > stale_after:
                expiry_status = "STALE"
            elif deadline is not None:
                expiry_status = "UNEXPIRED"
            else:
                expiry_status = "UNKNOWN"

            new_lifecycle = lifecycle
            if expiry_status == "EXPIRED" and lifecycle not in _TERMINAL_CAMPAIGN_STATES:
                new_lifecycle = "EXPIRED"
            elif accepting == 0 and lifecycle in {"DISCOVERED", "EVALUATING", "JOIN_REQUIRED"}:
                new_lifecycle = "PAUSED"

            connection.execute(
                "UPDATE campaigns SET expiry_status = ?, expiry_checked_at = ?, "
                "lifecycle_status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (expiry_status, observed_at, new_lifecycle, campaign_id),
            )
            _mark_stale_evidence(
                connection,
                campaign_id=campaign_id,
                now=current,
                stale_after=stale_after,
                terms_stale_after=terms_stale_after,
            )
            results.append(CampaignMonitorResult(campaign_id, expiry_status, new_lifecycle))
        connection.commit()
        return results
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def _mark_stale_evidence(
    connection,
    *,
    campaign_id: str,
    now: datetime,
    stale_after: timedelta,
    terms_stale_after: timedelta,
) -> None:
    rows = connection.execute(
        "SELECT fact_key, observed_at, status FROM campaign_evidence WHERE campaign_id = ?",
        (campaign_id,),
    ).fetchall()
    for fact_key, raw_observed, status in rows:
        if status not in {"OBSERVED", "UNKNOWN", "JOIN_REQUIRED"}:
            continue
        observed = parse_utc_datetime(raw_observed)
        age_limit = terms_stale_after if fact_key.startswith("terms.") else stale_after
        if observed is None or now - observed > age_limit:
            connection.execute(
                "UPDATE campaign_evidence SET status = 'STALE', "
                "notes = COALESCE(notes || ' ', '') || 'Evidence requires refresh.' "
                "WHERE campaign_id = ? AND fact_key = ?",
                (campaign_id, fact_key),
            )


def create_manual_submission_task(
    database: Database,
    *,
    campaign_id: str,
    post_permalink: str,
    published_at: str | datetime,
    now: datetime | None = None,
    urgent_within: timedelta = timedelta(minutes=5),
) -> SubmissionTask:
    """Queue a manual action reminder; never sends a Content Rewards submission."""
    post_permalink = normalize_instagram_permalink(post_permalink)
    published = parse_utc_datetime(published_at)
    if published is None:
        raise ValueError("published_at must be an ISO-8601 timestamp with a timezone")
    current = parse_utc_datetime(now or datetime.now(UTC))
    if current is None:
        raise ValueError("now must include a timezone")
    if published > current + timedelta(minutes=5):
        raise ValueError("published_at cannot be in the future")

    connection = database.connect()
    try:
        connection.execute("BEGIN")
        campaign = connection.execute(
            "SELECT allowed_platforms_json, accepting_clips, eligibility_status, "
            "expiry_status, deadline, lifecycle_status FROM campaigns WHERE id = ?",
            (campaign_id,),
        ).fetchone()
        if campaign is None:
            raise ValueError("Campaign was not found")
        duplicate = connection.execute(
            "SELECT id, campaign_id, published_at, deadline_at, status, manual_evidence "
            "FROM submission_tasks WHERE post_permalink = ?",
            (post_permalink,),
        ).fetchone()
        if duplicate is not None:
            if duplicate[1] != campaign_id:
                raise ValueError("This post URL is already assigned to another campaign")
            connection.commit()
            return SubmissionTask(
                duplicate[0],
                duplicate[1],
                post_permalink,
                parse_utc_datetime(duplicate[2]),
                parse_utc_datetime(duplicate[3]),
                duplicate[4],
                duplicate[5],
            )
        platforms = json.loads(campaign[0])
        if not isinstance(platforms, list) or "instagram" not in platforms:
            raise ValueError("Campaign Instagram eligibility is not verified")
        if campaign[1] != 1:
            raise ValueError("Campaign is not verified as accepting clips")
        if campaign[2] != "ELIGIBLE":
            raise ValueError("Creator/account eligibility is not verified")
        if campaign[3] == "EXPIRED" or campaign[5] == "EXPIRED":
            raise ValueError("Campaign is expired")
        exact_deadline = parse_utc_datetime(campaign[4]) if campaign[4] else None
        if exact_deadline is not None and exact_deadline <= published:
            raise ValueError("Campaign was expired at the post's published time")

        policy_row = connection.execute(
            "SELECT value_json, status FROM campaign_evidence "
            "WHERE campaign_id = ? AND fact_key = 'terms.submission_window_minutes'",
            (campaign_id,),
        ).fetchone()
        if policy_row is None or policy_row[1] != "OBSERVED" or policy_row[0] is None:
            raise ValueError("Verified submission-window evidence is unavailable")
        window_minutes = int(json.loads(policy_row[0]))
        deadline_at = published + timedelta(minutes=window_minutes)
        remaining = deadline_at - current
        status = (
            "EXPIRED"
            if deadline_at <= current
            else "URGENT"
            if remaining <= urgent_within
            else "ACTION_REQUIRED"
        )
        task_id = str(uuid.uuid4())
        connection.execute(
            "INSERT INTO submission_tasks (id, campaign_id, post_permalink, published_at, "
            "deadline_at, status, manual_evidence) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                task_id,
                campaign_id,
                post_permalink,
                published.isoformat(timespec="seconds"),
                deadline_at.isoformat(timespec="seconds"),
                status,
                "Manual Content Rewards action required; ClipForge did not submit the post.",
            ),
        )
        connection.commit()
        return SubmissionTask(task_id, campaign_id, post_permalink, published, deadline_at, status)
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def monitor_submission_tasks(
    database: Database,
    *,
    now: datetime | None = None,
    urgent_within: timedelta = timedelta(minutes=5),
) -> list[SubmissionTask]:
    """Mark due manual tasks urgent or expired without submitting anything."""
    current = parse_utc_datetime(now or datetime.now(UTC))
    if current is None:
        raise ValueError("now must include a timezone")
    connection = database.connect()
    tasks: list[SubmissionTask] = []
    try:
        connection.execute("BEGIN")
        rows = connection.execute(
            "SELECT id, campaign_id, post_permalink, published_at, deadline_at, status, "
            "manual_evidence FROM submission_tasks "
            "WHERE status IN ('ACTION_REQUIRED', 'URGENT')"
        ).fetchall()
        for row in rows:
            deadline = parse_utc_datetime(row[4])
            if deadline is None:
                status = "ACTION_REQUIRED"
            elif deadline <= current:
                status = "EXPIRED"
            elif deadline - current <= urgent_within:
                status = "URGENT"
            else:
                status = "ACTION_REQUIRED"
            connection.execute(
                "UPDATE submission_tasks SET status = ?, "
                "updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (status, row[0]),
            )
            tasks.append(
                SubmissionTask(
                    row[0],
                    row[1],
                    row[2],
                    parse_utc_datetime(row[3]),
                    deadline,
                    status,
                    row[6],
                )
            )
        connection.commit()
        return tasks
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def record_manual_submission_report(database: Database, *, task_id: str, evidence: str) -> None:
    """Record the user's report only; this does not verify an external submission."""
    note = evidence.strip()
    if not note:
        raise ValueError("evidence note is required")
    connection = database.connect()
    try:
        cursor = connection.execute(
            "UPDATE submission_tasks SET status = 'MANUALLY_REPORTED', manual_evidence = ?, "
            "updated_at = CURRENT_TIMESTAMP WHERE id = ? "
            "AND status IN ('ACTION_REQUIRED', 'URGENT')",
            (note[:1000], task_id),
        )
        if cursor.rowcount != 1:
            raise ValueError("Task not found or no longer actionable")
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
