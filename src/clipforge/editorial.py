"""Human editorial review records for heuristic clip candidates."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Literal

from clipforge.db import Database

ReviewDecision = Literal["APPROVED", "REJECTED"]


def record_candidate_review(
    database: Database,
    candidate_id: str,
    *,
    decision: ReviewDecision,
    actor: str,
    evidence: str,
    reviewed_at: datetime | None = None,
) -> str:
    """Record a human review and update candidate readiness in one transaction."""
    actor = actor.strip()
    evidence = evidence.strip()
    if decision not in {"APPROVED", "REJECTED"}:
        raise ValueError("decision must be APPROVED or REJECTED")
    if not actor or len(actor) > 120:
        raise ValueError("actor must contain between 1 and 120 characters")
    if not evidence or len(evidence) > 1000:
        raise ValueError("evidence must contain between 1 and 1000 characters")
    current = reviewed_at or datetime.now(UTC)
    if current.tzinfo is None or current.utcoffset() is None:
        raise ValueError("reviewed_at must include a timezone")
    timestamp = current.astimezone(UTC).isoformat(timespec="seconds")

    connection = database.connect()
    review_id = str(uuid.uuid4())
    try:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(
            "SELECT quality_status FROM clip_candidates WHERE id = ?", (candidate_id,)
        ).fetchone()
        if row is None:
            raise ValueError("Clip candidate was not found")
        if row[0] == "REJECTED" and decision == "APPROVED":
            raise ValueError("A rejected candidate cannot be approved")

        if decision == "APPROVED":
            connection.execute(
                "UPDATE clip_candidates SET quality_status = 'READY', "
                "rejection_reasons_json = '[]' WHERE id = ?",
                (candidate_id,),
            )
        else:
            connection.execute(
                "UPDATE clip_candidates SET quality_status = 'REJECTED', "
                "rejection_reasons_json = ? WHERE id = ?",
                (json.dumps([f"Editorial review rejected by {actor}: {evidence}"]), candidate_id),
            )

        connection.execute(
            "INSERT INTO approvals (id, entity_type, entity_id, action, status, "
            "requested_at, resolved_at, resolved_by, evidence) "
            "VALUES (?, 'clip_candidate', ?, 'EDITORIAL_REVIEW', ?, ?, ?, ?, ?)",
            (review_id, candidate_id, decision, timestamp, timestamp, actor, evidence),
        )
        connection.commit()
        return review_id
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
