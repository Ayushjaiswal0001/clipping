"""Campaign submission preparation without joining campaigns or external submission."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from clipforge.campaigns.monitoring import SubmissionTask, create_manual_submission_task
from clipforge.db import Database


@dataclass(frozen=True, slots=True)
class PreparedSubmission:
    submission_id: str
    campaign_id: str
    post_id: str
    task: SubmissionTask
    status: str = "ACTION_REQUIRED"


def prepare_campaign_submission(
    database: Database,
    *,
    campaign_id: str,
    post_id: str,
    now: datetime | None = None,
) -> PreparedSubmission:
    """Prepare an urgent manual handoff for a verified post and eligible campaign."""
    current = now or datetime.now(UTC)
    if current.tzinfo is None or current.utcoffset() is None:
        raise ValueError("now must include a timezone")
    connection = database.connect()
    try:
        post = connection.execute(
            "SELECT permalink, published_at, status FROM posts WHERE id = ? AND campaign_id = ?",
            (post_id, campaign_id),
        ).fetchone()
        if post is None or post[2] not in {"PUBLISHED", "VERIFIED"} or not post[0]:
            raise ValueError("A publicly verified campaign post is required")
        campaign = connection.execute(
            "SELECT eligibility_status, accepting_clips, expiry_status, "
            "rights_verification_status, allowed_platforms_json FROM campaigns WHERE id = ?",
            (campaign_id,),
        ).fetchone()
        if campaign is None:
            raise ValueError("Campaign was not found")
        if campaign[0] != "ELIGIBLE" or campaign[1] != 1 or campaign[2] == "EXPIRED":
            raise ValueError("Campaign eligibility or accepting status is unverified")
        if campaign[3] != "VERIFIED":
            raise ValueError("Campaign source rights are not verified")
        try:
            allowed_platforms = json.loads(campaign[4])
        except (TypeError, json.JSONDecodeError) as exc:
            raise ValueError("Campaign platform requirements are invalid") from exc
        if not isinstance(allowed_platforms, list) or not any(
            isinstance(platform, str) and platform.strip().casefold() == "instagram"
            for platform in allowed_platforms
        ):
            raise ValueError("Campaign has no verified Instagram platform eligibility")
        existing = connection.execute(
            "SELECT id, status FROM submissions WHERE campaign_id = ? AND post_id = ?",
            (campaign_id, post_id),
        ).fetchone()
        if existing is not None:
            task = create_manual_submission_task(
                database,
                campaign_id=campaign_id,
                post_permalink=post[0],
                published_at=post[1],
                now=current,
            )
            return PreparedSubmission(existing[0], campaign_id, post_id, task, existing[1])
    finally:
        connection.close()

    task = create_manual_submission_task(
        database,
        campaign_id=campaign_id,
        post_permalink=post[0],
        published_at=post[1],
        now=current,
    )
    submission_id = str(uuid.uuid4())
    connection = database.connect()
    try:
        connection.execute(
            "INSERT INTO submissions (id, campaign_id, post_id, status, response_evidence) "
            "VALUES (?, ?, ?, 'ACTION_REQUIRED', ?)",
            (
                submission_id,
                campaign_id,
                post_id,
                "ClipForge prepared an urgent manual action; no external request was sent.",
            ),
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return PreparedSubmission(submission_id, campaign_id, post_id, task)
