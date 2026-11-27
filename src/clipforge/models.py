"""Small domain types shared by the application's persistence layer."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class JobStatus(StrEnum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    RETRY_WAIT = "RETRY_WAIT"
    SUCCEEDED = "SUCCEEDED"
    DEAD_LETTER = "DEAD_LETTER"
    ACTION_REQUIRED = "ACTION_REQUIRED"


_JOB_TRANSITIONS: dict[JobStatus, frozenset[JobStatus]] = {
    JobStatus.QUEUED: frozenset({JobStatus.RUNNING, JobStatus.ACTION_REQUIRED}),
    JobStatus.RUNNING: frozenset(
        {
            JobStatus.SUCCEEDED,
            JobStatus.RETRY_WAIT,
            JobStatus.DEAD_LETTER,
            JobStatus.ACTION_REQUIRED,
        }
    ),
    JobStatus.RETRY_WAIT: frozenset({JobStatus.QUEUED, JobStatus.DEAD_LETTER}),
    JobStatus.SUCCEEDED: frozenset(),
    JobStatus.DEAD_LETTER: frozenset(),
    JobStatus.ACTION_REQUIRED: frozenset({JobStatus.QUEUED}),
}


def validate_job_transition(current: JobStatus, target: JobStatus) -> None:
    """Raise ``ValueError`` when a job state transition is not permitted."""
    if target not in _JOB_TRANSITIONS[current]:
        raise ValueError(f"Invalid job transition: {current.value} -> {target.value}")


@dataclass(frozen=True, slots=True)
class Job:
    """Immutable view of a persisted unit of work."""

    job_id: str
    job_type: str
    entity_id: str | None
    status: JobStatus
    attempts: int
    idempotency_key: str
    created_at: datetime
