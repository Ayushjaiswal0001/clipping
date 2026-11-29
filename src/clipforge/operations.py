"""Persistent job recovery, quota accounting, notifications and analytics snapshots."""

from __future__ import annotations

import json
import math
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit

from clipforge.campaigns.monitoring import monitor_submission_tasks
from clipforge.db import Database


class QuotaExceeded(RuntimeError):
    """Raised before measured work exceeds its configured resource limit."""


class PermanentJobError(RuntimeError):
    """Raised when retrying a job cannot make it succeed."""

    def __init__(self, error_code: str) -> None:
        if not error_code or len(error_code) > 100 or not error_code.replace("_", "").isalnum():
            raise ValueError("Permanent job error code must be a short alphanumeric identifier")
        self.error_code = error_code.upper()
        super().__init__(self.error_code)


@dataclass(frozen=True, slots=True)
class QuotaUsage:
    quota_key: str
    used: float
    requested: float
    limit: float
    period: str


@dataclass(frozen=True, slots=True)
class QueueJob:
    job_id: str
    job_type: str
    entity_id: str | None
    status: str
    attempts: int
    max_attempts: int
    idempotency_key: str


@dataclass(frozen=True, slots=True)
class JobExecution:
    job_id: str
    status: str
    error_code: str | None = None


@dataclass(frozen=True, slots=True)
class OperationsReport:
    queued_jobs: int
    running_jobs: int
    retry_jobs: int
    dead_letter_jobs: int
    urgent_submissions: int
    unacknowledged_alerts: int
    storage_bytes: int


def check_quota(
    database: Database,
    quota_key: str,
    requested: float,
    *,
    now: datetime | None = None,
) -> QuotaUsage:
    """Check a configured period quota without recording or reserving usage."""
    if requested < 0 or not math.isfinite(requested):
        raise ValueError("Requested usage must be finite and nonnegative")
    current = _aware_utc(now or datetime.now(UTC))
    connection = database.connect()
    try:
        return _check_quota_in_connection(connection, quota_key, requested, current)
    finally:
        connection.close()


def record_usage(
    database: Database,
    *,
    quota_key: str,
    quantity: float,
    unit: str,
    idempotency_key: str,
    evidence: str,
    entity_id: str | None = None,
    now: datetime | None = None,
) -> str:
    """Consume quota after an operation starts, idempotently and with evidence."""
    if quantity < 0 or not math.isfinite(quantity):
        raise ValueError("Usage quantity must be finite and nonnegative")
    if not unit.strip() or not idempotency_key.strip() or not evidence.strip():
        raise ValueError("Usage unit, idempotency key and evidence are required")
    current = _aware_utc(now or datetime.now(UTC))
    event_id = str(uuid.uuid4())
    connection = database.connect()
    try:
        # Serialize the quota read and event write so concurrent workers cannot
        # both consume the same remaining capacity.
        connection.execute("BEGIN IMMEDIATE")
        existing = connection.execute(
            "SELECT id FROM usage_events WHERE idempotency_key = ?", (idempotency_key,)
        ).fetchone()
        if existing:
            connection.commit()
            return existing[0]
        _check_quota_in_connection(connection, quota_key, quantity, current)
        connection.execute(
            "INSERT INTO usage_events (id, event_type, quantity, unit, entity_id, "
            "occurred_at, evidence, idempotency_key) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                event_id,
                quota_key,
                quantity,
                unit,
                entity_id,
                current.isoformat(timespec="seconds"),
                evidence[:1000],
                idempotency_key,
            ),
        )
        connection.commit()
        return event_id
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def enqueue_job(
    database: Database,
    *,
    job_type: str,
    entity_id: str | None,
    idempotency_key: str,
    max_attempts: int = 5,
) -> QueueJob:
    if not job_type.strip() or not idempotency_key.strip():
        raise ValueError("job_type and idempotency_key are required")
    if max_attempts < 1 or max_attempts > 10:
        raise ValueError("max_attempts must be between 1 and 10")
    connection = database.connect()
    try:
        connection.execute(
            "INSERT OR IGNORE INTO jobs (id, job_type, entity_id, idempotency_key, max_attempts) "
            "VALUES (?, ?, ?, ?, ?)",
            (str(uuid.uuid4()), job_type, entity_id, idempotency_key, max_attempts),
        )
        row = connection.execute(
            "SELECT id, job_type, entity_id, status, attempts, max_attempts, idempotency_key "
            "FROM jobs WHERE idempotency_key = ?",
            (idempotency_key,),
        ).fetchone()
        connection.commit()
        return QueueJob(*row)
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def claim_next_job(database: Database, *, now: datetime | None = None) -> QueueJob | None:
    """Atomically claim one due job with a conditional state update."""
    current = _aware_utc(now or datetime.now(UTC))
    stamp = current.isoformat(timespec="seconds")
    connection = database.connect()
    try:
        connection.execute("BEGIN IMMEDIATE")
        running = connection.execute(
            "SELECT COUNT(*) FROM jobs WHERE status = 'RUNNING'"
        ).fetchone()[0]
        limit = connection.execute(
            "SELECT limit_value FROM usage_quotas WHERE quota_key = 'concurrent_jobs'"
        ).fetchone()
        max_concurrent = int(limit[0]) if limit else 1
        if running >= max_concurrent:
            connection.rollback()
            return None
        candidate = connection.execute(
            "SELECT id FROM jobs WHERE status IN ('QUEUED', 'RETRY_WAIT') "
            "AND attempts < max_attempts AND (next_attempt_at IS NULL OR next_attempt_at <= ?) "
            "ORDER BY created_at, id LIMIT 1",
            (stamp,),
        ).fetchone()
        if candidate is None:
            connection.commit()
            return None
        cursor = connection.execute(
            "UPDATE jobs SET status = 'RUNNING', attempts = attempts + 1, started_at = ?, "
            "last_error = NULL, next_attempt_at = NULL WHERE id = ? "
            "AND status IN ('QUEUED', 'RETRY_WAIT')",
            (stamp, candidate[0]),
        )
        if cursor.rowcount != 1:
            connection.rollback()
            return None
        row = connection.execute(
            "SELECT id, job_type, entity_id, status, attempts, max_attempts, idempotency_key "
            "FROM jobs WHERE id = ?",
            (candidate[0],),
        ).fetchone()
        connection.commit()
        return QueueJob(*row)
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def finish_job(database: Database, job_id: str, *, now: datetime | None = None) -> None:
    current = _aware_utc(now or datetime.now(UTC))
    connection = database.connect()
    try:
        connection.execute("BEGIN IMMEDIATE")
        cursor = connection.execute(
            "UPDATE jobs SET status = 'SUCCEEDED', completed_at = ?, last_error = NULL "
            "WHERE id = ? AND status = 'RUNNING'",
            (current.isoformat(timespec="seconds"), job_id),
        )
        if cursor.rowcount != 1:
            raise ValueError("Only a running job can succeed")
        connection.execute("DELETE FROM job_locks WHERE owner_id = ?", (job_id,))
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def fail_job(
    database: Database,
    job_id: str,
    *,
    error_code: str,
    now: datetime | None = None,
    base_backoff_seconds: int = 30,
    permanent: bool = False,
) -> str:
    if base_backoff_seconds < 0:
        raise ValueError("base_backoff_seconds must be nonnegative")
    current = _aware_utc(now or datetime.now(UTC))
    connection = database.connect()
    try:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(
            "SELECT attempts, max_attempts, status FROM jobs WHERE id = ?", (job_id,)
        ).fetchone()
        if row is None or row[2] != "RUNNING":
            raise ValueError("Only a running job can fail")
        attempts, maximum = int(row[0]), int(row[1])
        if permanent or attempts >= maximum:
            status = "DEAD_LETTER"
            next_attempt = None
        else:
            status = "RETRY_WAIT"
            delay = min(base_backoff_seconds * (2 ** (attempts - 1)), 3600)
            next_attempt = (current + timedelta(seconds=delay)).isoformat(timespec="seconds")
        cursor = connection.execute(
            "UPDATE jobs SET status = ?, last_error = ?, next_attempt_at = ?, "
            "completed_at = NULL WHERE id = ? AND status = 'RUNNING' AND attempts = ?",
            (status, error_code[:100], next_attempt, job_id, attempts),
        )
        if cursor.rowcount != 1:
            raise ValueError("Job state changed before failure could be recorded")
        connection.execute("DELETE FROM job_locks WHERE owner_id = ?", (job_id,))
        connection.commit()
        return status
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def execute_next_job(
    database: Database,
    handlers: Mapping[str, Callable[[QueueJob], object]],
    *,
    now: datetime | None = None,
) -> JobExecution | None:
    """Claim and execute one allowlisted job, persisting retry or terminal state."""
    job = claim_next_job(database, now=now)
    if job is None:
        return None
    handler = handlers.get(job.job_type)
    if handler is None:
        status = fail_job(
            database,
            job.job_id,
            error_code="UNSUPPORTED_JOB_TYPE",
            now=now,
            permanent=True,
        )
        return JobExecution(job.job_id, status, "UNSUPPORTED_JOB_TYPE")
    try:
        handler(job)
    except PermanentJobError as exc:
        status = fail_job(
            database,
            job.job_id,
            error_code=exc.error_code,
            now=now,
            permanent=True,
        )
        return JobExecution(job.job_id, status, exc.error_code)
    except Exception as exc:
        # Persist the exception class only; exception messages may contain paths,
        # provider details or other data that should not enter operational logs.
        error_code = type(exc).__name__.upper()[:100]
        status = fail_job(database, job.job_id, error_code=error_code, now=now)
        return JobExecution(job.job_id, status, error_code)
    finish_job(database, job.job_id, now=now)
    return JobExecution(job.job_id, "SUCCEEDED")


def recover_stale_jobs(
    database: Database,
    *,
    now: datetime | None = None,
    stale_after: timedelta = timedelta(minutes=30),
) -> dict[str, int]:
    if stale_after <= timedelta(0):
        raise ValueError("stale_after must be positive")
    current = _aware_utc(now or datetime.now(UTC))
    stale_before = (current - stale_after).isoformat(timespec="seconds")
    stamp = current.isoformat(timespec="seconds")
    connection = database.connect()
    try:
        connection.execute("BEGIN IMMEDIATE")
        rows = connection.execute(
            "SELECT j.id, j.attempts, j.max_attempts, j.started_at FROM jobs AS j "
            "WHERE j.status = 'RUNNING' AND j.started_at < ? "
            "AND NOT EXISTS (SELECT 1 FROM job_locks AS l "
            "WHERE l.owner_id = j.id AND l.expires_at > ?)",
            (stale_before, stamp),
        ).fetchall()
        recovered = 0
        dead = 0
        for row in rows:
            if int(row[1]) >= int(row[2]):
                cursor = connection.execute(
                    "UPDATE jobs SET status = 'DEAD_LETTER', last_error = 'STALE_JOB_MAX_ATTEMPTS' "
                    "WHERE id = ? AND status = 'RUNNING' AND started_at = ?",
                    (row[0], row[3]),
                )
                dead += cursor.rowcount
            else:
                delay = min(30 * (2 ** max(0, int(row[1]) - 1)), 3600)
                due = (current + timedelta(seconds=delay)).isoformat(timespec="seconds")
                cursor = connection.execute(
                    "UPDATE jobs SET status = 'RETRY_WAIT', next_attempt_at = ?, "
                    "last_error = 'STALE_JOB_RECOVERED' WHERE id = ? "
                    "AND status = 'RUNNING' AND started_at = ?",
                    (due, row[0], row[3]),
                )
                recovered += cursor.rowcount
            connection.execute("DELETE FROM job_locks WHERE owner_id = ?", (row[0],))
        connection.execute("DELETE FROM job_locks WHERE expires_at <= ?", (stamp,))
        connection.commit()
        return {"retried": recovered, "dead_letter": dead}
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def acquire_job_lock(
    database: Database,
    *,
    lock_key: str,
    owner_id: str,
    now: datetime | None = None,
    lease: timedelta = timedelta(minutes=10),
) -> bool:
    if not lock_key.strip() or not owner_id.strip():
        raise ValueError("lock_key and owner_id are required")
    if lease <= timedelta(0):
        raise ValueError("lease must be positive")
    current = _aware_utc(now or datetime.now(UTC))
    connection = database.connect()
    try:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            "DELETE FROM job_locks WHERE lock_key = ? AND expires_at <= ?",
            (lock_key, current.isoformat(timespec="seconds")),
        )
        connection.execute(
            "INSERT OR IGNORE INTO job_locks (lock_key, owner_id, acquired_at, expires_at) "
            "VALUES (?, ?, ?, ?)",
            (
                lock_key,
                owner_id,
                current.isoformat(timespec="seconds"),
                (current + lease).isoformat(timespec="seconds"),
            ),
        )
        acquired = (
            connection.execute(
                "SELECT owner_id FROM job_locks WHERE lock_key = ?", (lock_key,)
            ).fetchone()[0]
            == owner_id
        )
        connection.commit()
        return acquired
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def release_job_lock(database: Database, *, lock_key: str, owner_id: str) -> bool:
    connection = database.connect()
    try:
        cursor = connection.execute(
            "DELETE FROM job_locks WHERE lock_key = ? AND owner_id = ?",
            (lock_key, owner_id),
        )
        connection.commit()
        return cursor.rowcount == 1
    finally:
        connection.close()


def record_post_metrics(
    database: Database,
    *,
    post_id: str,
    evidence_source: str,
    captured_at: datetime,
    views: int | None = None,
    reach: int | None = None,
    likes: int | None = None,
    comments: int | None = None,
    shares: int | None = None,
    saves: int | None = None,
) -> None:
    """Store a documented metrics snapshot; no undocumented scraping is used."""
    if captured_at.tzinfo is None or captured_at.utcoffset() is None:
        raise ValueError("captured_at must include a timezone")
    if not _is_https_url(evidence_source):
        raise ValueError("Metrics evidence source must be an HTTPS URL")
    values = {
        "views": views,
        "reach": reach,
        "likes": likes,
        "comments": comments,
        "shares": shares,
        "saves": saves,
    }
    if any(
        value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < 0)
        for value in values.values()
    ):
        raise ValueError("Post metrics must be nonnegative integers or unknown")
    if not evidence_source.strip():
        raise ValueError("Post metric evidence source is required")
    if captured_at.tzinfo is None or captured_at.utcoffset() is None:
        raise ValueError("Post metric timestamp must include a timezone")
    engagement = (
        round((likes + comments + shares + saves) / reach, 6)
        if reach and all(value is not None for value in (likes, comments, shares, saves))
        else None
    )
    stamp = captured_at.astimezone(UTC).isoformat(timespec="seconds")
    connection = database.connect()
    try:
        connection.execute(
            "INSERT INTO post_metrics (id, post_id, captured_at, views, reach, likes, comments, "
            "shares, saves, engagement_rate, evidence_source, raw_metrics_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(post_id, captured_at) DO UPDATE SET views = excluded.views, "
            "reach = excluded.reach, likes = excluded.likes, comments = excluded.comments, "
            "shares = excluded.shares, saves = excluded.saves, "
            "engagement_rate = excluded.engagement_rate, "
            "evidence_source = excluded.evidence_source, "
            "raw_metrics_json = excluded.raw_metrics_json",
            (
                str(uuid.uuid4()),
                post_id,
                stamp,
                views,
                reach,
                likes,
                comments,
                shares,
                saves,
                engagement,
                evidence_source,
                json.dumps(values),
            ),
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def analytics_summary(database: Database) -> dict[str, int | float]:
    connection = database.connect()
    try:
        post_counts = {
            row[0]: int(row[1])
            for row in connection.execute("SELECT status, COUNT(*) FROM posts GROUP BY status")
        }
        metrics = connection.execute(
            "WITH latest AS (SELECT *, ROW_NUMBER() OVER (PARTITION BY post_id "
            "ORDER BY captured_at DESC) AS row_number FROM post_metrics) "
            "SELECT COALESCE(SUM(views), 0), COALESCE(SUM(reach), 0), "
            "COALESCE(SUM(likes), 0), COALESCE(SUM(comments), 0), "
            "COALESCE(SUM(shares), 0), COALESCE(SUM(saves), 0), COUNT(*) "
            "FROM latest WHERE row_number = 1"
        ).fetchone()
        failures = int(
            connection.execute(
                "SELECT COUNT(*) FROM jobs WHERE status IN ('DEAD_LETTER', 'ACTION_REQUIRED')"
            ).fetchone()[0]
        )
    finally:
        connection.close()
    return {
        "posts_by_status": post_counts,
        "views": int(metrics[0]),
        "reach": int(metrics[1]),
        "likes": int(metrics[2]),
        "comments": int(metrics[3]),
        "shares": int(metrics[4]),
        "saves": int(metrics[5]),
        "posts_with_metrics": int(metrics[6]),
        "failed_jobs": failures,
    }


def quota_usage_report(
    database: Database, *, now: datetime | None = None
) -> list[dict[str, float | str]]:
    """Report measured usage and remaining capacity for each configured quota."""
    current = _aware_utc(now or datetime.now(UTC))
    connection = database.connect()
    try:
        quotas = connection.execute(
            "SELECT quota_key, limit_value, period FROM usage_quotas ORDER BY quota_key"
        ).fetchall()
    finally:
        connection.close()
    result = []
    for key, limit_value, period in quotas:
        usage = check_quota(database, key, 0, now=current)
        result.append(
            {
                "quota_key": key,
                "period": period,
                "used": usage.used,
                "limit": float(limit_value),
                "remaining": max(0.0, float(limit_value) - usage.used),
            }
        )
    return result


def notify(
    database: Database,
    *,
    severity: str,
    category: str,
    message: str,
    entity_id: str | None = None,
) -> str:
    if severity not in {"INFO", "WARNING", "ERROR", "URGENT"}:
        raise ValueError("Unsupported notification severity")
    connection = database.connect()
    try:
        if entity_id:
            existing = connection.execute(
                "SELECT id FROM notifications WHERE severity = ? AND category = ? "
                "AND entity_id = ? AND acknowledged_at IS NULL",
                (severity, category, entity_id),
            ).fetchone()
            if existing:
                return existing[0]
        notification_id = str(uuid.uuid4())
        connection.execute(
            "INSERT INTO notifications (id, severity, category, message, entity_id) "
            "VALUES (?, ?, ?, ?, ?)",
            (notification_id, severity, category, message[:1000], entity_id),
        )
        connection.commit()
        return notification_id
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def monitor_submissions_and_notify(
    database: Database,
    *,
    now: datetime | None = None,
) -> int:
    tasks = monitor_submission_tasks(database, now=now)
    created = 0
    for task in tasks:
        if task.status == "URGENT":
            notify(
                database,
                severity="URGENT",
                category="campaign_submission_deadline",
                message=(
                    f"Submit this public post manually to Content Rewards before "
                    f"{task.deadline_at.isoformat()}. ClipForge has not submitted it."
                ),
                entity_id=task.task_id,
            )
            created += 1
    return created


def operations_report(database: Database, *, storage_root: Path | None = None) -> OperationsReport:
    connection = database.connect()
    try:
        statuses = {
            row[0]: int(row[1])
            for row in connection.execute("SELECT status, COUNT(*) FROM jobs GROUP BY status")
        }
        urgent = int(
            connection.execute(
                "SELECT COUNT(*) FROM submission_tasks WHERE status = 'URGENT'"
            ).fetchone()[0]
        )
        alerts = int(
            connection.execute(
                "SELECT COUNT(*) FROM notifications WHERE acknowledged_at IS NULL"
            ).fetchone()[0]
        )
        persisted = int(
            connection.execute(
                "SELECT COALESCE(SUM(file_size_bytes), 0) FROM rendered_assets"
            ).fetchone()[0]
        )
    finally:
        connection.close()
    local_storage = 0
    if storage_root is not None:
        root = Path(storage_root).expanduser().resolve()
        if root.exists():
            local_storage = sum(path.stat().st_size for path in root.rglob("*") if path.is_file())
    return OperationsReport(
        statuses.get("QUEUED", 0),
        statuses.get("RUNNING", 0),
        statuses.get("RETRY_WAIT", 0),
        statuses.get("DEAD_LETTER", 0),
        urgent,
        alerts,
        max(persisted, local_storage),
    )


def cleanup_partial_artifacts(
    storage_root: Path,
    *,
    older_than: timedelta = timedelta(days=7),
    now: datetime | None = None,
) -> dict[str, int]:
    """Delete only old regular ``*.partial`` files contained in an explicit storage root."""
    if older_than < timedelta(hours=1):
        raise ValueError("Cleanup age must be at least one hour")
    root = Path(storage_root).expanduser()
    if root.is_symlink():
        raise ValueError("Storage root must not be a symbolic link")
    root = root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Storage root must be a directory")
    current = _aware_utc(now or datetime.now(UTC))
    cutoff = current.timestamp() - older_than.total_seconds()
    removed_files = 0
    removed_bytes = 0
    for path in root.rglob("*.partial"):
        if path.is_symlink() or not path.is_file():
            continue
        try:
            path.resolve(strict=True).relative_to(root)
            stat = path.stat(follow_symlinks=False)
        except (OSError, ValueError):
            continue
        if stat.st_mtime >= cutoff:
            continue
        path.unlink()
        removed_files += 1
        removed_bytes += stat.st_size
    return {"removed_files": removed_files, "removed_bytes": removed_bytes}


def _find_usage(database: Database, idempotency_key: str) -> str | None:
    connection = database.connect()
    try:
        row = connection.execute(
            "SELECT id FROM usage_events WHERE idempotency_key = ?", (idempotency_key,)
        ).fetchone()
        return row[0] if row else None
    finally:
        connection.close()


def _check_quota_in_connection(
    connection,
    quota_key: str,
    requested: float,
    current: datetime,
) -> QuotaUsage:
    quota = connection.execute(
        "SELECT limit_value, period FROM usage_quotas WHERE quota_key = ?",
        (quota_key,),
    ).fetchone()
    if quota is None:
        raise QuotaExceeded(f"Quota {quota_key} is not configured")
    limit_value = float(quota[0])
    period = quota[1]
    start = _period_start(period, current)
    used = float(
        connection.execute(
            "SELECT COALESCE(SUM(quantity), 0) FROM usage_events "
            "WHERE event_type = ? AND occurred_at >= ?",
            (quota_key, start.isoformat(timespec="seconds")),
        ).fetchone()[0]
    )
    status = QuotaUsage(quota_key, used, requested, limit_value, period)
    if used + requested > limit_value:
        raise QuotaExceeded(
            f"Quota exceeded for {quota_key}: {used:g} used + {requested:g} requested "
            f"is above {limit_value:g} per {period.lower()} period"
        )
    return status


def _period_start(period: str, current: datetime) -> datetime:
    if period == "DAILY":
        return datetime.combine(current.date(), datetime.min.time(), tzinfo=UTC)
    if period == "MONTHLY":
        return datetime(current.year, current.month, 1, tzinfo=UTC)
    if period == "LIFETIME":
        return datetime(2000, 1, 1, tzinfo=UTC)
    raise ValueError("Unsupported usage period")


def _aware_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timestamp must include a timezone")
    return value.astimezone(UTC)


def _is_https_url(value: str) -> bool:
    parts = urlsplit(value)
    return (
        parts.scheme == "https"
        and bool(parts.hostname)
        and not parts.username
        and not parts.password
    )
