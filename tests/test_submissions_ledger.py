import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

from clipforge.campaigns.base import CampaignData
from clipforge.campaigns.discovery import _upsert_campaigns
from clipforge.config import Settings
from clipforge.db import Database
from clipforge.ledger import record_reward, revenue_report, transition_reward
from clipforge.submissions import prepare_campaign_submission


class SubmissionAndLedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Database(Settings(database_path=Path(self.temp.name) / "db.sqlite"))
        self.database.migrate()
        self.now = datetime(2026, 11, 27, 12, tzinfo=UTC)
        campaign = CampaignData(
            external_campaign_id="12345678-1234-1234-1234-123456789abc",
            name="Mock eligible campaign",
            url="https://contentrewards.com/c/campaigns/12345678-1234-1234-1234-123456789abc",
        )
        _upsert_campaigns(self.database, [campaign], adapter_name="content-rewards")
        connection = self.database.connect()
        try:
            self.campaign_id = connection.execute("SELECT id FROM campaigns").fetchone()[0]
            connection.execute(
                "UPDATE campaigns SET allowed_platforms_json = '[\"instagram\"]', "
                "eligibility_status = 'ELIGIBLE', accepting_clips = 1, "
                "expiry_status = 'UNEXPIRED', lifecycle_status = 'ACTIVE', "
                "rights_verification_status = 'VERIFIED' WHERE id = ?",
                (self.campaign_id,),
            )
            connection.execute(
                "INSERT INTO campaign_evidence (campaign_id, fact_key, value_json, status, "
                "evidence_url, observed_at) VALUES (?, 'terms.submission_window_minutes', '30', "
                "'OBSERVED', 'https://contentrewards.com/terms', ?)",
                (self.campaign_id, self.now.isoformat()),
            )
            connection.execute(
                "INSERT INTO instagram_accounts (id, external_user_id, username) "
                "VALUES ('account-1', 'user-1', 'clipnest7876')"
            )
            connection.execute(
                "INSERT INTO source_assets (id, campaign_id, source_url, authorization_status, "
                "authorization_evidence) VALUES ('source-1', ?, 'local://authorized', "
                "'AUTHORIZED', "
                "'rights verified for test fixture')",
                (self.campaign_id,),
            )
            connection.execute(
                "INSERT INTO clips (id, campaign_id, source_asset_id, start_seconds, end_seconds, "
                "render_status) VALUES ('clip-1', ?, 'source-1', 0, 25, 'READY')",
                (self.campaign_id,),
            )
            connection.execute(
                "INSERT INTO posts (id, account_id, campaign_id, clip_id, idempotency_key, "
                "status, published_at, permalink) VALUES ('post-1', 'account-1', ?, 'clip-1', "
                "'publish-key-1', 'VERIFIED', ?, 'https://www.instagram.com/reel/Abc123/')",
                (self.campaign_id, (self.now - timedelta(minutes=29)).isoformat()),
            )
            connection.commit()
        finally:
            connection.close()

    def tearDown(self):
        self.temp.cleanup()

    def test_campaign_submission_preparation_is_urgent_and_idempotent(self):
        first = prepare_campaign_submission(
            self.database,
            campaign_id=self.campaign_id,
            post_id="post-1",
            now=self.now,
        )
        duplicate = prepare_campaign_submission(
            self.database,
            campaign_id=self.campaign_id,
            post_id="post-1",
            now=self.now,
        )
        self.assertEqual(first.submission_id, duplicate.submission_id)
        self.assertEqual(first.task.status, "URGENT")
        self.assertEqual(first.task.deadline_at, self.now + timedelta(minutes=1))
        self.assertEqual(first.status, "ACTION_REQUIRED")
        connection = self.database.connect()
        try:
            count = connection.execute(
                "SELECT COUNT(*) FROM submissions WHERE campaign_id = ? AND post_id = 'post-1'",
                (self.campaign_id,),
            ).fetchone()[0]
            external_ref = connection.execute(
                "SELECT external_reference FROM submissions WHERE id = ?",
                (first.submission_id,),
            ).fetchone()[0]
        finally:
            connection.close()
        self.assertEqual(count, 1)
        self.assertIsNone(external_ref)

    def test_submission_preparation_rejects_unverified_post_and_campaign(self):
        connection = self.database.connect()
        try:
            connection.execute("UPDATE posts SET status = 'QUEUED' WHERE id = 'post-1'")
            connection.commit()
        finally:
            connection.close()
        with self.assertRaisesRegex(ValueError, "publicly verified"):
            prepare_campaign_submission(
                self.database,
                campaign_id=self.campaign_id,
                post_id="post-1",
                now=self.now,
            )

    def test_submission_preparation_rejects_campaign_without_instagram_platform(self):
        prepared = prepare_campaign_submission(
            self.database,
            campaign_id=self.campaign_id,
            post_id="post-1",
            now=self.now,
        )
        self.assertEqual(prepared.status, "ACTION_REQUIRED")
        connection = self.database.connect()
        try:
            connection.execute(
                "UPDATE campaigns SET allowed_platforms_json = '[]' WHERE id = ?",
                (self.campaign_id,),
            )
            connection.commit()
        finally:
            connection.close()
        with self.assertRaisesRegex(ValueError, "no verified Instagram platform"):
            prepare_campaign_submission(
                self.database,
                campaign_id=self.campaign_id,
                post_id="post-1",
                now=self.now,
            )

    def test_estimated_rewards_stay_separate_from_payable_and_paid(self):
        estimated = record_reward(
            self.database,
            campaign_id=self.campaign_id,
            post_id="post-1",
            amount=12.5,
            currency="USD",
            status="ESTIMATED",
            calculation_method="CPM estimate from verified post views",
            evidence_source="ClipForge estimate; not a provider payout record",
            idempotency_key="estimate:post-1:v1",
        )
        duplicate = record_reward(
            self.database,
            campaign_id=self.campaign_id,
            post_id="post-1",
            amount=12.5,
            currency="USD",
            status="ESTIMATED",
            calculation_method="same calculation",
            evidence_source="same estimate",
            idempotency_key="estimate:post-1:v1",
        )
        self.assertEqual(estimated.entry_id, duplicate.entry_id)
        self.assertEqual(revenue_report(self.database).estimated, {"USD": 12.5})
        self.assertEqual(revenue_report(self.database).payable, {})
        with self.assertRaisesRegex(ValueError, "Invalid reward transition"):
            transition_reward(
                self.database,
                estimated.entry_id,
                target_status="PAID",
                evidence_url="https://provider.example/payouts/123",
                external_reference="payout-123",
            )
        transition_reward(
            self.database,
            estimated.entry_id,
            target_status="APPROVED",
            evidence_url="https://contentrewards.com/campaigns/approved",
        )
        transition_reward(
            self.database,
            estimated.entry_id,
            target_status="PAYABLE",
            evidence_url="https://contentrewards.com/payouts/payable",
        )
        transition_reward(
            self.database,
            estimated.entry_id,
            target_status="PAID",
            evidence_url="https://provider.example/payouts/123",
            external_reference="payout-123",
        )
        report = revenue_report(self.database)
        self.assertEqual(report.estimated, {})
        self.assertEqual(report.payable, {})
        self.assertEqual(report.paid, {"USD": 12.5})

    def test_paid_status_requires_manual_payout_reference_and_evidence(self):
        entry = record_reward(
            self.database,
            campaign_id=self.campaign_id,
            amount=2.0,
            currency="USD",
            status="APPROVED",
            calculation_method="Provider reward amount",
            evidence_source="https://contentrewards.com/campaigns/approved",
            idempotency_key="approved:campaign-1",
        )
        with self.assertRaisesRegex(ValueError, "payout reference"):
            transition_reward(
                self.database,
                entry.entry_id,
                target_status="PAID",
                evidence_url="https://provider.example/payouts/123",
            )
        with self.assertRaisesRegex(ValueError, "HTTPS evidence"):
            transition_reward(
                self.database,
                entry.entry_id,
                target_status="PAYABLE",
                evidence_url="http://provider.example/payouts/123",
            )


if __name__ == "__main__":
    unittest.main()
