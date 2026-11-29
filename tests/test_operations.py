import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Barrier

from clipforge.config import Settings
from clipforge.db import Database
from clipforge.operations import (
    PermanentJobError,
    QuotaExceeded,
    acquire_job_lock,
    analytics_summary,
    claim_next_job,
    cleanup_partial_artifacts,
    enqueue_job,
    execute_next_job,
    fail_job,
    finish_job,
    quota_usage_report,
    record_post_metrics,
    record_usage,
    recover_stale_jobs,
    release_job_lock,
)


class OperationsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Database(Settings(database_path=Path(self.temp.name) / "db.sqlite"))
        self.database.migrate()
        self.now = datetime(2026, 11, 27, 12, tzinfo=UTC)

    def tearDown(self):
        self.temp.cleanup()

    def test_quota_usage_is_idempotent_and_blocks_overrun(self):
        connection = self.database.connect()
        try:
            connection.execute(
                "UPDATE usage_quotas SET limit_value = 2 "
                "WHERE quota_key = 'source_duration_seconds'"
            )
            connection.commit()
        finally:
            connection.close()
        first = record_usage(
            self.database,
            quota_key="source_duration_seconds",
            quantity=1.5,
            unit="seconds",
            idempotency_key="source-1",
            entity_id="source-1",
            evidence="ffprobe duration",
            now=self.now,
        )
        duplicate = record_usage(
            self.database,
            quota_key="source_duration_seconds",
            quantity=1.5,
            unit="seconds",
            idempotency_key="source-1",
            entity_id="source-1",
            evidence="duplicate discovery",
            now=self.now,
        )
        self.assertEqual(first, duplicate)
        with self.assertRaises(QuotaExceeded):
            record_usage(
                self.database,
                quota_key="source_duration_seconds",
                quantity=0.6,
                unit="seconds",
                idempotency_key="source-2",
                evidence="another source",
                now=self.now,
            )
        report = quota_usage_report(self.database, now=self.now)
        source_quota = next(row for row in report if row["quota_key"] == "source_duration_seconds")
        self.assertEqual(source_quota["used"], 1.5)
        self.assertEqual(source_quota["remaining"], 0.5)

    def test_concurrent_quota_consumers_cannot_oversubscribe(self):
        connection = self.database.connect()
        try:
            connection.execute(
                "UPDATE usage_quotas SET limit_value = 1 "
                "WHERE quota_key = 'source_duration_seconds'"
            )
            connection.commit()
        finally:
            connection.close()
        barrier = Barrier(2)

        def consume(index):
            barrier.wait()
            try:
                return record_usage(
                    self.database,
                    quota_key="source_duration_seconds",
                    quantity=0.75,
                    unit="seconds",
                    idempotency_key=f"parallel-source-{index}",
                    evidence="parallel quota regression",
                    now=self.now,
                )
            except QuotaExceeded:
                return "quota-exceeded"

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(consume, (1, 2)))
        self.assertEqual(sum(result != "quota-exceeded" for result in results), 1)
        usage = next(
            row
            for row in quota_usage_report(self.database, now=self.now)
            if row["quota_key"] == "source_duration_seconds"
        )
        self.assertEqual(usage["used"], 0.75)

    def test_job_claim_retry_backoff_and_dead_letter(self):
        queued = enqueue_job(
            self.database,
            job_type="transcribe",
            entity_id="source-1",
            idempotency_key="transcribe:source-1",
            max_attempts=2,
        )
        duplicate = enqueue_job(
            self.database,
            job_type="transcribe",
            entity_id="source-1",
            idempotency_key="transcribe:source-1",
            max_attempts=2,
        )
        self.assertEqual(queued.job_id, duplicate.job_id)
        first = claim_next_job(self.database, now=self.now)
        self.assertEqual(first.status, "RUNNING")
        self.assertEqual(first.attempts, 1)
        self.assertIsNone(claim_next_job(self.database, now=self.now))
        self.assertEqual(
            fail_job(self.database, first.job_id, error_code="MODEL_TEMPORARY", now=self.now),
            "RETRY_WAIT",
        )
        self.assertIsNone(claim_next_job(self.database, now=self.now + timedelta(seconds=29)))
        second = claim_next_job(self.database, now=self.now + timedelta(seconds=30))
        self.assertEqual(second.attempts, 2)
        self.assertEqual(
            fail_job(self.database, second.job_id, error_code="MODEL_TEMPORARY", now=self.now),
            "DEAD_LETTER",
        )
        self.assertIsNone(claim_next_job(self.database, now=self.now + timedelta(hours=2)))

    def test_worker_executes_allowlisted_job_and_persists_success(self):
        queued = enqueue_job(
            self.database,
            job_type="transcribe",
            entity_id="source-1",
            idempotency_key="worker:transcribe:source-1",
        )
        handled = []
        execution = execute_next_job(
            self.database, {"transcribe": lambda job: handled.append(job.job_id)}, now=self.now
        )
        self.assertEqual(handled, [queued.job_id])
        self.assertEqual(execution.job_id, queued.job_id)
        self.assertEqual(execution.status, "SUCCEEDED")
        connection = self.database.connect()
        try:
            row = connection.execute(
                "SELECT status, attempts, last_error FROM jobs WHERE id = ?", (queued.job_id,)
            ).fetchone()
        finally:
            connection.close()
        self.assertEqual(tuple(row), ("SUCCEEDED", 1, None))

    def test_worker_retries_transient_errors_without_persisting_exception_message(self):
        queued = enqueue_job(
            self.database,
            job_type="transcribe",
            entity_id="source-1",
            idempotency_key="worker:transient:source-1",
        )

        def fail(_job):
            raise RuntimeError("private path and credential-like detail")

        execution = execute_next_job(self.database, {"transcribe": fail}, now=self.now)
        self.assertEqual(execution.status, "RETRY_WAIT")
        self.assertEqual(execution.error_code, "RUNTIMEERROR")
        connection = self.database.connect()
        try:
            row = connection.execute(
                "SELECT status, last_error FROM jobs WHERE id = ?", (queued.job_id,)
            ).fetchone()
        finally:
            connection.close()
        self.assertEqual(tuple(row), ("RETRY_WAIT", "RUNTIMEERROR"))

    def test_worker_dead_letters_unknown_and_permanent_jobs(self):
        unknown = enqueue_job(
            self.database,
            job_type="not-registered",
            entity_id=None,
            idempotency_key="worker:unknown",
        )
        result = execute_next_job(self.database, {}, now=self.now)
        self.assertEqual(
            (result.job_id, result.status, result.error_code),
            (unknown.job_id, "DEAD_LETTER", "UNSUPPORTED_JOB_TYPE"),
        )

        permanent = enqueue_job(
            self.database,
            job_type="transcribe",
            entity_id="blocked-source",
            idempotency_key="worker:permanent",
        )

        def block(_job):
            raise PermanentJobError("SOURCE_RIGHTS_BLOCKED")

        result = execute_next_job(
            self.database,
            {"transcribe": block},
            now=self.now + timedelta(seconds=1),
        )
        self.assertEqual(
            (result.job_id, result.status, result.error_code),
            (permanent.job_id, "DEAD_LETTER", "SOURCE_RIGHTS_BLOCKED"),
        )

    def test_concurrent_claimers_respect_global_running_job_limit(self):
        connection = self.database.connect()
        try:
            connection.execute(
                "UPDATE usage_quotas SET limit_value = 1 WHERE quota_key = 'concurrent_jobs'"
            )
            connection.commit()
        finally:
            connection.close()
        for index in (1, 2):
            enqueue_job(
                self.database,
                job_type="transcribe",
                entity_id=f"source-{index}",
                idempotency_key=f"parallel-transcribe-{index}",
            )
        barrier = Barrier(2)

        def claim(_index):
            barrier.wait()
            return claim_next_job(self.database, now=self.now)

        with ThreadPoolExecutor(max_workers=2) as executor:
            claims = list(executor.map(claim, (1, 2)))
        self.assertEqual(sum(item is not None for item in claims), 1)
        connection = self.database.connect()
        try:
            running = connection.execute(
                "SELECT COUNT(*) FROM jobs WHERE status = 'RUNNING'"
            ).fetchone()[0]
        finally:
            connection.close()
        self.assertEqual(running, 1)

    def test_stale_job_recovery_and_job_lock_leases(self):
        job = enqueue_job(
            self.database,
            job_type="render",
            entity_id="candidate-1",
            idempotency_key="render:candidate-1",
            max_attempts=3,
        )
        connection = self.database.connect()
        try:
            connection.execute(
                "UPDATE jobs SET status = 'RUNNING', attempts = 1, started_at = ? WHERE id = ?",
                ((self.now - timedelta(hours=1)).isoformat(), job.job_id),
            )
            connection.commit()
        finally:
            connection.close()
        self.assertEqual(
            recover_stale_jobs(self.database, now=self.now), {"retried": 1, "dead_letter": 0}
        )

        self.assertTrue(
            acquire_job_lock(
                self.database, lock_key="campaign-discovery", owner_id="runner-1", now=self.now
            )
        )
        self.assertFalse(
            acquire_job_lock(
                self.database, lock_key="campaign-discovery", owner_id="runner-2", now=self.now
            )
        )
        self.assertTrue(
            acquire_job_lock(
                self.database,
                lock_key="campaign-discovery",
                owner_id="runner-2",
                now=self.now + timedelta(minutes=11),
            )
        )
        self.assertFalse(
            release_job_lock(self.database, lock_key="campaign-discovery", owner_id="runner-1")
        )
        self.assertTrue(
            release_job_lock(self.database, lock_key="campaign-discovery", owner_id="runner-2")
        )

    def test_stale_recovery_does_not_retry_a_job_with_an_active_execution_lock(self):
        job = enqueue_job(
            self.database,
            job_type="transcribe",
            entity_id="source-1",
            idempotency_key="transcribe:long-running-source",
        )
        connection = self.database.connect()
        try:
            connection.execute(
                "UPDATE jobs SET status = 'RUNNING', attempts = 1, started_at = ? WHERE id = ?",
                ((self.now - timedelta(hours=1)).isoformat(), job.job_id),
            )
            connection.commit()
        finally:
            connection.close()
        self.assertTrue(
            acquire_job_lock(
                self.database,
                lock_key="transcribe:source-1:small",
                owner_id=job.job_id,
                now=self.now,
                lease=timedelta(hours=2),
            )
        )
        self.assertEqual(
            recover_stale_jobs(self.database, now=self.now), {"retried": 0, "dead_letter": 0}
        )
        self.assertEqual(
            recover_stale_jobs(self.database, now=self.now + timedelta(hours=3)),
            {"retried": 1, "dead_letter": 0},
        )

    def test_eight_hour_worker_lease_recovers_after_abrupt_loss(self):
        job = enqueue_job(
            self.database,
            job_type="transcribe",
            entity_id="source-crash",
            idempotency_key="transcribe:source-crash:small:cpu-int8",
        )
        claimed = claim_next_job(self.database, now=self.now)
        self.assertEqual(claimed.job_id, job.job_id)
        self.assertTrue(
            acquire_job_lock(
                self.database,
                lock_key="transcribe:source-crash:small",
                owner_id=job.job_id,
                now=self.now,
                lease=timedelta(hours=8),
            )
        )

        # Simulate abrupt process loss: leave the RUNNING job and lease untouched.
        before_expiry = self.now + timedelta(hours=8) - timedelta(seconds=1)
        self.assertEqual(
            recover_stale_jobs(self.database, now=before_expiry),
            {"retried": 0, "dead_letter": 0},
        )
        self.assertEqual(
            recover_stale_jobs(self.database, now=self.now + timedelta(hours=8)),
            {"retried": 1, "dead_letter": 0},
        )
        connection = self.database.connect()
        try:
            recovered = connection.execute(
                "SELECT status, last_error FROM jobs WHERE id = ?", (job.job_id,)
            ).fetchone()
        finally:
            connection.close()
        self.assertEqual(tuple(recovered), ("RETRY_WAIT", "STALE_JOB_RECOVERED"))

    def test_invalid_job_lock_and_recovery_limits_are_rejected(self):
        with self.assertRaises(ValueError):
            acquire_job_lock(self.database, lock_key=" ", owner_id="runner", now=self.now)
        with self.assertRaises(ValueError):
            acquire_job_lock(
                self.database,
                lock_key="lock",
                owner_id="runner",
                now=self.now,
                lease=timedelta(0),
            )
        with self.assertRaises(ValueError):
            recover_stale_jobs(self.database, now=self.now, stale_after=timedelta(0))
        with self.assertRaises(ValueError):
            fail_job(self.database, "missing", error_code="X", base_backoff_seconds=-1)

    def test_successful_job_cannot_be_claimed_again(self):
        queued = enqueue_job(
            self.database,
            job_type="campaign-discovery",
            entity_id=None,
            idempotency_key="discover:day-1",
        )
        claimed = claim_next_job(self.database, now=self.now)
        self.assertEqual(claimed.job_id, queued.job_id)
        finish_job(self.database, claimed.job_id)
        self.assertIsNone(claim_next_job(self.database, now=self.now + timedelta(hours=1)))

    def test_metrics_use_latest_snapshot_and_require_evidence(self):
        campaign_id = "campaign-1"
        connection = self.database.connect()
        try:
            connection.execute(
                "INSERT INTO campaigns (id, platform, external_campaign_id, name) "
                "VALUES (?, 'test', 'external-1', 'Test campaign')",
                (campaign_id,),
            )
            connection.execute(
                "INSERT INTO instagram_accounts (id, external_user_id, username) "
                "VALUES ('account-1', 'user-1', 'clipnest7876')"
            )
            connection.execute(
                "INSERT INTO source_assets (id, campaign_id, source_url) "
                "VALUES ('source-1', ?, 'local://authorized-test')",
                (campaign_id,),
            )
            connection.execute(
                "INSERT INTO clips (id, campaign_id, source_asset_id, start_seconds, end_seconds) "
                "VALUES ('clip-1', ?, 'source-1', 0, 20)",
                (campaign_id,),
            )
            connection.execute(
                "INSERT INTO posts (id, account_id, campaign_id, clip_id, idempotency_key, status) "
                "VALUES ('post-1', 'account-1', ?, 'clip-1', 'post-key-1', 'VERIFIED')",
                (campaign_id,),
            )
            connection.commit()
        finally:
            connection.close()
        older = self.now - timedelta(hours=1)
        record_post_metrics(
            self.database,
            post_id="post-1",
            evidence_source="https://www.instagram.com/clipnest7876/",
            captured_at=older,
            views=100,
            reach=80,
            likes=10,
            comments=2,
            shares=1,
            saves=1,
        )
        record_post_metrics(
            self.database,
            post_id="post-1",
            evidence_source="https://www.instagram.com/clipnest7876/",
            captured_at=self.now,
            views=200,
            reach=150,
            likes=20,
            comments=4,
            shares=2,
            saves=2,
        )
        summary = analytics_summary(self.database)
        self.assertEqual(summary["views"], 200)
        self.assertEqual(summary["posts_with_metrics"], 1)
        self.assertEqual(summary["likes"], 20)
        with self.assertRaisesRegex(ValueError, "HTTPS URL"):
            record_post_metrics(
                self.database,
                post_id="post-1",
                evidence_source="file://metrics",
                captured_at=self.now,
                views=1,
            )
        with self.assertRaisesRegex(ValueError, "nonnegative integers"):
            record_post_metrics(
                self.database,
                post_id="post-1",
                evidence_source="https://www.instagram.com/clipnest7876/",
                captured_at=self.now,
                views=1.5,
            )
        with self.assertRaisesRegex(ValueError, "timezone"):
            record_post_metrics(
                self.database,
                post_id="post-1",
                evidence_source="https://www.instagram.com/clipnest7876/",
                captured_at=datetime(2026, 11, 27, 12),
                views=1,
            )

    def test_cleanup_removes_only_old_partial_files_inside_storage_root(self):
        root = Path(self.temp.name) / "media"
        root.mkdir()
        old_partial = root / "stale.partial"
        old_partial.write_bytes(b"stale")
        new_partial = root / "current.partial"
        new_partial.write_bytes(b"keep")
        source_file = root / "source.mp4"
        source_file.write_bytes(b"source")
        outside = Path(self.temp.name) / "outside.partial"
        outside.write_bytes(b"outside")
        cutoff = self.now.timestamp() - timedelta(days=8).total_seconds()
        os.utime(old_partial, (cutoff, cutoff))
        report = cleanup_partial_artifacts(root, now=self.now)
        self.assertEqual(report, {"removed_files": 1, "removed_bytes": 5})
        self.assertFalse(old_partial.exists())
        self.assertTrue(new_partial.exists())
        self.assertTrue(source_file.exists())
        self.assertTrue(outside.exists())


if __name__ == "__main__":
    unittest.main()
