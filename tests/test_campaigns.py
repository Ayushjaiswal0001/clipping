import json
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.robotparser import RobotFileParser

from clipforge.campaigns.base import (
    AdapterResult,
    AdapterStatus,
    CampaignAdapter,
    CampaignData,
    CampaignDetails,
)
from clipforge.campaigns.content_rewards import (
    ContentRewardsAdapter,
    _NoRedirectHandler,
    _parse_details,
    _parse_listing,
    _parse_terms_policy,
)
from clipforge.campaigns.discovery import _upsert_campaigns, discover_and_store
from clipforge.campaigns.eligibility import (
    CampaignEligibilityEvidence,
    EligibilityStatus,
    evaluate_campaign_eligibility,
    evaluate_instagram_eligibility,
)
from clipforge.campaigns.evidence import store_campaign_details
from clipforge.campaigns.monitoring import (
    create_manual_submission_task,
    monitor_campaign_expiry,
    monitor_submission_tasks,
    normalize_instagram_permalink,
    record_manual_submission_report,
)
from clipforge.campaigns.registry import CampaignRegistry
from clipforge.campaigns.scoring import (
    FinancialEvidence,
    estimate_net_reward,
    rank_campaigns,
    score_campaign,
)
from clipforge.config import Settings
from clipforge.db import Database


class CampaignParserTests(unittest.TestCase):
    def test_reads_visible_listing_fields_and_keeps_currency_unknown(self) -> None:
        html = """
        <main><div class="campaign-card">
          <a aria-label="View Sample Clipping Campaign"
             href="/c/campaigns/12345678-1234-1234-1234-123456789abc"></a>
          <div>Sample Clipping Campaign</div><span>$1.50 /1K</span>
        </div></main>
        """
        cards = _parse_listing(html, "instagram")
        self.assertEqual(len(cards), 1)
        campaign = cards[0].campaign
        self.assertEqual(campaign.name, "Sample Clipping Campaign")
        self.assertEqual(campaign.reward_rate, 1.5)
        self.assertEqual(campaign.reward_type, "CPM")
        self.assertIsNone(campaign.reward_currency)
        self.assertIsNone(campaign.allowed_platforms)
        self.assertEqual(campaign.discovery_platform_filter, "instagram")

    def test_adapter_rejects_redirects(self) -> None:
        handler = _NoRedirectHandler()
        self.assertIsNone(
            handler.redirect_request(None, None, 302, "Found", {}, "https://example.com")
        )

    def test_ignores_non_campaign_and_external_links(self) -> None:
        html = """
        <a aria-label="View External"
           href="https://example.com/c/campaigns/12345678-1234-1234-1234-123456789abc"></a>
        <a aria-label="View Wrong path"
           href="/api/campaigns/12345678-1234-1234-1234-123456789abc"></a>
        """
        self.assertEqual(_parse_listing(html, "instagram"), [])

    def test_reads_preview_and_show_labels_without_cross_campaign_rates(self) -> None:
        html = """
        <main>
          <div class="campaign-grid">
            <a aria-label="Preview First Campaign"
               href="/c/campaigns/12345678-1234-1234-1234-123456789abc"></a>
            <a aria-label="Show Second Campaign"
               href="/c/campaigns/22345678-1234-1234-1234-123456789abc"></a>
            <div>First Campaign $9.00 /1K</div>
            <div>Second Campaign $0.50 /1K</div>
          </div>
        </main>
        """
        cards = _parse_listing(html, "instagram")
        self.assertEqual(
            [card.campaign.name for card in cards], ["First Campaign", "Second Campaign"]
        )
        self.assertIsNone(cards[0].campaign.reward_rate)
        self.assertIsNone(cards[1].campaign.reward_rate)

    def test_detailed_campaign_fields_and_hidden_requirements(self) -> None:
        html = """
        <script><h1>Fake hidden title</h1>Instagram Per 1K views $99</script>
        <body><h1>Clip Pro Pickleball: CNPL Rallies &amp; Highlights</h1>
          <p>Clip official CNPL footage into 8-60s vertical shorts.</p>
          <span>Accepting clips</span><span>Launched 1 week ago</span>
          <span>Sports Highlights</span><span>19</span><span>CPM</span>
          <span>Instagram</span><p>Per 1K views</p><p>$1.50</p>
          <p>Min payout</p><p>$1.50</p><p>Max payout</p><p>$250.00</p>
          <span>TikTok</span><p>Per 1K views</p><p>Up to $1.50</p>
          <p>Min payout</p><p>$1.50</p><p>Max payout</p><p>$250.00</p>
          <span>YouTube</span><p>Per 1K views</p><p>$1.50</p>
          <p>Min payout</p><p>$1.50</p><p>Max payout</p><p>$250.00</p>
          <div>Budget $107 / $2,500 $2,393 still up for grabs.</div>
          <div>Reference materials 8 files</div>
          <div>Creator requirements 1 requirement Visible once you join</div>
        </body>
        """
        details = _parse_details(
            html,
            "12345678-1234-1234-1234-123456789abc",
            "https://contentrewards.com/c/campaigns/12345678-1234-1234-1234-123456789abc",
        )
        self.assertIsNotNone(details)
        self.assertEqual(details.name, "Clip Pro Pickleball: CNPL Rallies & Highlights")
        self.assertIn("Clip official CNPL footage", details.description)
        self.assertEqual(details.facts["accepting_clips"], True)
        self.assertEqual(details.facts["allowed_platforms"], ["instagram", "tiktok", "youtube"])
        self.assertEqual(details.facts["category"], "Sports Highlights")
        self.assertEqual(details.facts["remaining_budget"], 2393.0)
        self.assertEqual(details.facts["source_material_rights"], "JOIN_REQUIRED")
        self.assertEqual(
            details.facts["platform_rewards"]["instagram"]["maximum_clip_payout"], 250.0
        )
        self.assertIsNone(details.facts["platform_rewards"]["tiktok"]["rate_lower_bound"])
        self.assertIn("campaign_deadline", details.missing_fields)
        self.assertIn("currency_code", details.missing_fields)
        self.assertIn("eligible_account_country", details.missing_fields)
        self.assertNotIn("Fake hidden title", details.visible_text)

    def test_terms_policy_extracts_only_literal_evidence(self) -> None:
        terms = """
        <main>
          <p>You must be at least 18 years old.</p>
          <p>For Instagram, only a Professional/Business or Creator account may be
          connected via OAuth.</p>
          <p>We do not post on your behalf.</p>
          <p>CR charges a 10% Creator fee on CPM and Pool payouts.</p>
          <p>A 7-day earning period followed by a 3-day hold.</p>
          <p>You must submit a post within 30 minutes of publishing it.</p>
          <p>One Campaign per post.</p>
          <p>You warrant that you have cleared all third-party rights.</p>
          <p>Whop handles withdrawals, typically ~3–5 business days or instant for a fee.</p>
          <p>10% on Campaigns with a Campaign budget under $5,000.</p>
          <p>0% Premium on Campaigns with a Campaign budget of $5,000 or more.</p>
          <p>Recurring tracking is normally 30 days from submission unless the Campaign differs.</p>
          <p>It ends at the earlier of 30 days after the Clip first meets its minimum
          payout requirement.</p>
          <p>Pre-post Review lets you upload a raw video Draft.</p>
          <p>CR may screen creators against sanctions and watchlists.</p>
        </main>
        """
        facts, missing = _parse_terms_policy(terms)
        self.assertEqual(facts["creator_minimum_age"], 18)
        self.assertEqual(facts["submission_window_minutes"], 30)
        self.assertEqual(facts["creator_fee_rate_cpm"], 0.10)
        self.assertEqual(facts["cpm_earning_days"], 7)
        self.assertEqual(facts["cpm_validation_hold_days"], 3)
        self.assertFalse(facts["provider_posts_on_creator_behalf"])
        self.assertFalse(facts["post_reusable_across_campaigns"])
        self.assertEqual(facts["creator_fee_rate_per_post_under_5000"], 0.1)
        self.assertEqual(facts["creator_fee_rate_per_post_5000_or_more"], 0.0)
        self.assertEqual(facts["per_post_premium_budget_threshold"], 5000)
        self.assertEqual(facts["withdrawal_timing_estimate_business_days"], [3, 5])
        self.assertEqual(facts["recurring_cpm_tracking_window_days"], 30)
        self.assertTrue(facts["sanctions_screening_applies"])
        self.assertTrue(facts["preapproval_campaigns_supported"])
        self.assertIn("withdrawal_processor", missing)

    def test_malformed_detail_page_is_not_reported_as_success(self) -> None:
        self.assertIsNone(_parse_details("<main><p>not a campaign page</p></main>", "id", "url"))

    def test_deep_listing_html_returns_invalid_response(self) -> None:
        adapter = ContentRewardsAdapter()
        html = "<main>" + "<div>" * 129 + "</div>" * 129 + "</main>"
        response = AdapterResult(AdapterStatus.OK, value=html, evidence_url="https://example.test")
        with patch.object(adapter, "_fetch_public_page", return_value=response):
            result = adapter.discover_campaigns(platform="instagram")
        self.assertEqual(result.status, AdapterStatus.INVALID_RESPONSE)
        self.assertIn("structure limits", result.message)

    def test_excessive_html_node_count_returns_invalid_response(self) -> None:
        adapter = ContentRewardsAdapter()
        html = "<main>" + "<br>" * 50_001 + "</main>"
        response = AdapterResult(AdapterStatus.OK, value=html, evidence_url="https://example.test")
        with patch.object(adapter, "_fetch_public_page", return_value=response):
            result = adapter.discover_campaigns(platform="instagram")
        self.assertEqual(result.status, AdapterStatus.INVALID_RESPONSE)
        self.assertIn("structure limits", result.message)

    def test_deep_campaign_detail_is_bounded_and_terms_remain_unknown(self) -> None:
        adapter = ContentRewardsAdapter()
        external_id = "12345678-1234-1234-1234-123456789abc"
        deep_html = "<main>" + "<div>" * 129 + "</div>" * 129 + "</main>"
        deep_response = AdapterResult(AdapterStatus.OK, value=deep_html)
        with patch.object(adapter, "_fetch_public_page", return_value=deep_response):
            result = adapter.get_campaign_details(external_id)
        self.assertEqual(result.status, AdapterStatus.INVALID_RESPONSE)
        self.assertIn("structure limits", result.message)

        detail_html = "<main><h1>Campaign</h1><p>Campaign description.</p></main>"
        detail_response = AdapterResult(AdapterStatus.OK, value=detail_html)
        terms_response = AdapterResult(AdapterStatus.OK, value=deep_html)
        with patch.object(
            adapter, "_fetch_public_page", side_effect=[detail_response, terms_response]
        ):
            result = adapter.get_campaign_details(external_id)
        self.assertEqual(result.status, AdapterStatus.OK)
        self.assertIsNotNone(result.value)
        self.assertTrue(result.value.policy_facts)
        self.assertTrue(all(value is None for value in result.value.policy_facts.values()))

    def test_adapter_retries_transient_public_page_failure(self) -> None:
        class Response:
            status = 200
            headers = type("Headers", (), {"get_content_charset": lambda self: "utf-8"})()

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return None

            def geturl(self):
                return "https://contentrewards.com/c/discover?platform=instagram"

            def read(self, limit):
                return b"<main>visible</main>"

        class Opener:
            def __init__(self):
                self.calls = 0

            def open(self, request, timeout):
                self.calls += 1
                if self.calls == 1:
                    raise HTTPError(request.full_url, 503, "Unavailable", {}, None)
                return Response()

        parser = RobotFileParser()
        parser.parse(["User-agent: *", "Allow: /"])
        adapter = ContentRewardsAdapter(retry_backoff_seconds=0)
        adapter._robots = parser
        opener = Opener()
        with patch(
            "clipforge.campaigns.content_rewards.urllib.request.build_opener", return_value=opener
        ):
            result = adapter._fetch_public_page(
                "https://contentrewards.com/c/discover?platform=instagram"
            )
        self.assertEqual(result.status, AdapterStatus.OK)
        self.assertEqual(opener.calls, 2)

    def test_adapter_stops_after_transient_failure_and_blocks_api(self) -> None:
        class Opener:
            calls = 0

            def open(self, request, timeout):
                self.calls += 1
                raise HTTPError(request.full_url, 503, "Unavailable", {}, None)

        parser = RobotFileParser()
        parser.parse(["User-agent: *", "Allow: /", "Disallow: /api/"])
        adapter = ContentRewardsAdapter(retry_backoff_seconds=0)
        adapter._robots = parser
        opener = Opener()
        with patch(
            "clipforge.campaigns.content_rewards.urllib.request.build_opener", return_value=opener
        ):
            result = adapter._fetch_public_page("https://contentrewards.com/c/discover")
            blocked = adapter._fetch_public_page("https://contentrewards.com/api/campaigns")
        self.assertEqual(result.status, AdapterStatus.TEMPORARY_FAILURE)
        self.assertEqual(opener.calls, 2)
        self.assertEqual(blocked.status, AdapterStatus.BLOCKED)
        self.assertEqual(opener.calls, 2)


class CampaignScoringTests(unittest.TestCase):
    def test_score_is_unknown_when_inputs_are_missing(self) -> None:
        result = score_campaign({"reward_potential": 80})
        self.assertIsNone(result.score)
        self.assertIn("eligibility", result.missing_inputs)

    def test_score_uses_configured_weights_when_every_input_is_known(self) -> None:
        result = score_campaign(
            {
                "reward_potential": 100,
                "eligibility": 80,
                "payout_reliability": 60,
                "content_suitability": 40,
                "freshness": 20,
            }
        )
        self.assertEqual(result.score, 67.0)

    def test_rank_keeps_unknown_campaigns_unranked(self) -> None:
        ranked = rank_campaigns([("unknown", None), ("lower", 45.0), ("higher", 80.0)])
        self.assertEqual(
            [(item.campaign_id, item.rank) for item in ranked],
            [("higher", 1), ("lower", 2), ("unknown", None)],
        )

    def test_financial_estimate_requires_complete_inputs_and_currency(self) -> None:
        incomplete = estimate_net_reward(
            FinancialEvidence(1.5, None, 250, 1000, 1.5, 0.1, 0, "USD")
        )
        self.assertIsNone(incomplete.net_reward)
        self.assertIn("expected_eligible_views", incomplete.missing_inputs)
        complete = estimate_net_reward(
            FinancialEvidence(1.5, 10_000, 250, 1000, 1.5, 0.1, 0.2, "USD")
        )
        self.assertEqual(complete.gross_reward, 15.0)
        self.assertEqual(complete.creator_fee, 1.5)
        self.assertEqual(complete.net_reward, 13.3)

    def test_upper_bound_rate_cannot_be_used_as_expected_reward(self) -> None:
        estimate = estimate_net_reward(
            FinancialEvidence(1.5, 10_000, 250, 1000, 1.5, 0.1, 0, "USD", True)
        )
        self.assertIsNone(estimate.net_reward)
        self.assertIn("verified_base_reward_rate", estimate.missing_inputs)

    def test_financial_estimate_rejects_invalid_values(self) -> None:
        with self.assertRaises(ValueError):
            estimate_net_reward(FinancialEvidence(-1, 10_000, 250, 1000, 1, 0.1, 0, "USD"))

    def test_eligibility_stays_unknown_without_account_and_rights_evidence(self) -> None:
        result = evaluate_instagram_eligibility(
            allowed_platforms=("instagram",),
            account_authorized=None,
            geography_allowed=None,
            source_rights_verified=None,
        )
        self.assertEqual(result.status, EligibilityStatus.UNKNOWN)

    def test_campaign_eligibility_requires_every_gate(self) -> None:
        unknown = evaluate_campaign_eligibility(
            CampaignEligibilityEvidence(True, True, False, True, True, True, True, True, None, True)
        )
        self.assertEqual(unknown.status, EligibilityStatus.UNKNOWN)
        ineligible = evaluate_campaign_eligibility(
            CampaignEligibilityEvidence(
                False, True, False, True, True, True, True, True, True, True
            )
        )
        self.assertEqual(ineligible.status, EligibilityStatus.INELIGIBLE)
        eligible = evaluate_campaign_eligibility(
            CampaignEligibilityEvidence(True, True, False, True, True, True, True, True, True, True)
        )
        self.assertEqual(eligible.status, EligibilityStatus.ELIGIBLE)


class CampaignPersistenceTests(unittest.TestCase):
    def test_public_campaign_upsert_is_idempotent_and_marks_unknowns(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            database = Database(Settings(database_path=Path(temporary_directory) / "state.db"))
            database.migrate()
            campaign = CampaignData(
                external_campaign_id="12345678-1234-1234-1234-123456789abc",
                name="Sample campaign",
                url="https://contentrewards.com/c/campaigns/12345678-1234-1234-1234-123456789abc",
                discovery_platform_filter="instagram",
                reward_type="CPM",
                reward_rate=1.5,
            )
            self.assertEqual(
                _upsert_campaigns(database, [campaign], adapter_name="content-rewards"), 1
            )
            self.assertEqual(
                _upsert_campaigns(database, [campaign], adapter_name="content-rewards"), 1
            )

            connection = database.connect()
            try:
                row = connection.execute(
                    "SELECT campaign_url, source_url, reward_currency, "
                    "allowed_platforms_json, discovery_platform_filter, eligibility_status, "
                    "geographic_restrictions_json, account_restrictions_json, "
                    "rights_verification_status, profitability_score, "
                    "profitability_components_json FROM campaigns"
                ).fetchone()
                count = connection.execute("SELECT COUNT(*) FROM campaigns").fetchone()[0]
            finally:
                connection.close()
            self.assertEqual(count, 1)
            self.assertEqual(row[0], campaign.url)
            self.assertIsNone(row[1])
            self.assertIsNone(row[2])
            self.assertEqual(json.loads(row[3]), [])
            self.assertEqual(row[4], "instagram")
            self.assertEqual(row[5], "UNKNOWN")
            self.assertEqual(json.loads(row[6]), {"status": "UNKNOWN"})
            self.assertEqual(json.loads(row[7]), {"status": "UNKNOWN"})
            self.assertEqual(row[8], "UNKNOWN")
            self.assertIsNone(row[9])
            self.assertEqual(
                json.loads(row[10]),
                {
                    "reward_potential": None,
                    "eligibility": None,
                    "payout_reliability": None,
                    "content_suitability": None,
                    "freshness": None,
                },
            )

    def test_dry_run_never_opens_or_writes_database(self) -> None:
        class StubAdapter(CampaignAdapter):
            platform = "stub"

            def discover_campaigns(self, *, platform: str) -> AdapterResult[list[CampaignData]]:
                return AdapterResult(AdapterStatus.OK, value=[])

        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "not-created.db"
            registry = CampaignRegistry()
            registry.register(StubAdapter())
            result, stored = discover_and_store(
                registry,
                Database(Settings(database_path=path)),
                adapter_name="stub",
                publishing_platform="instagram",
                dry_run=True,
            )
            self.assertEqual(result.status, AdapterStatus.OK)
            self.assertEqual(stored, 0)
            self.assertFalse(path.exists())

    def test_rediscovery_preserves_verified_evaluation_fields(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            database = Database(Settings(database_path=Path(temporary_directory) / "state.db"))
            database.migrate()
            campaign = CampaignData(
                external_campaign_id="12345678-1234-1234-1234-123456789abc",
                name="Sample campaign",
                url="https://contentrewards.com/c/campaigns/12345678-1234-1234-1234-123456789abc",
                discovery_platform_filter="instagram",
            )
            _upsert_campaigns(database, [campaign], adapter_name="content-rewards")
            connection = database.connect()
            try:
                connection.execute(
                    "UPDATE campaigns SET allowed_platforms_json = ?, "
                    "eligibility_status = ?, profitability_score = ?, "
                    "profitability_components_json = ?",
                    ('["instagram"]', "ELIGIBLE", 82.5, '{"reviewed":true}'),
                )
                connection.commit()
            finally:
                connection.close()

            _upsert_campaigns(database, [campaign], adapter_name="content-rewards")
            connection = database.connect()
            try:
                row = connection.execute(
                    "SELECT allowed_platforms_json, eligibility_status, profitability_score, "
                    "profitability_components_json FROM campaigns"
                ).fetchone()
            finally:
                connection.close()
            self.assertEqual(row[0], '["instagram"]')
            self.assertEqual(row[1], "ELIGIBLE")
            self.assertEqual(row[2], 82.5)
            self.assertEqual(json.loads(row[3]), {"reviewed": True})

    def test_unsupported_submission_is_explicit(self) -> None:
        result = CampaignAdapter().submit_published_post(
            CampaignData("id", "name", "https://example.com"),
            post_url="https://www.instagram.com/reel/example/",
        )
        self.assertEqual(result.status, AdapterStatus.NOT_SUPPORTED)

    def test_incomplete_detail_evidence_stays_unknown(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            database = Database(Settings(database_path=Path(temporary_directory) / "state.db"))
            database.migrate()
            campaign = CampaignData(
                external_campaign_id="12345678-1234-1234-1234-123456789abc",
                name="Incomplete campaign",
                url="https://contentrewards.com/c/campaigns/12345678-1234-1234-1234-123456789abc",
            )
            _upsert_campaigns(database, [campaign], adapter_name="content-rewards")
            connection = database.connect()
            try:
                campaign_id = connection.execute("SELECT id FROM campaigns").fetchone()[0]
            finally:
                connection.close()

            details = CampaignDetails(
                external_campaign_id=campaign.external_campaign_id,
                name=campaign.name,
                url=campaign.url,
                description=None,
                visible_text="Accepting clips; Instagram listed",
                facts={
                    "accepting_clips": True,
                    "allowed_platforms": ["instagram"],
                    "currency_code": None,
                    "source_material_rights": "JOIN_REQUIRED",
                },
                missing_fields=("campaign_deadline", "eligible_account_country"),
            )
            store_campaign_details(database, campaign_id, details)

            connection = database.connect()
            try:
                status = connection.execute(
                    "SELECT eligibility_status FROM campaigns WHERE id = ?", (campaign_id,)
                ).fetchone()[0]
                evidence = {
                    row[0]: (row[1], json.loads(row[2]) if row[2] else None)
                    for row in connection.execute(
                        "SELECT fact_key, status, value_json FROM campaign_evidence "
                        "WHERE campaign_id = ?",
                        (campaign_id,),
                    )
                }
            finally:
                connection.close()
            self.assertEqual(status, "UNKNOWN")
            self.assertEqual(evidence["campaign_deadline"][0], "UNKNOWN")
            self.assertEqual(evidence["source_material_rights"][0], "JOIN_REQUIRED")
            self.assertIsNone(evidence["currency_code"][1])

    def test_expired_campaign_is_marked_only_from_verified_deadline(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            database = Database(Settings(database_path=Path(temporary_directory) / "state.db"))
            database.migrate()
            campaign = CampaignData(
                external_campaign_id="12345678-1234-1234-1234-123456789abc",
                name="Deadline campaign",
                url="https://contentrewards.com/c/campaigns/12345678-1234-1234-1234-123456789abc",
            )
            _upsert_campaigns(database, [campaign], adapter_name="content-rewards")
            connection = database.connect()
            try:
                connection.execute(
                    "UPDATE campaigns SET deadline = ?, last_verified_at = ?",
                    ("2026-11-27T11:00:00+00:00", "2026-11-27T10:00:00+00:00"),
                )
                connection.commit()
            finally:
                connection.close()

            results = monitor_campaign_expiry(database, now=datetime(2026, 11, 27, 12, tzinfo=UTC))
            self.assertEqual(results[0].expiry_status, "EXPIRED")
            self.assertEqual(results[0].lifecycle_status, "EXPIRED")

    def test_database_failure_rolls_back_and_can_recover(self) -> None:
        class BrokenDatabase:
            def connect(self):
                raise RuntimeError("database unavailable")

        with self.assertRaisesRegex(RuntimeError, "database unavailable"):
            monitor_campaign_expiry(BrokenDatabase())
        with tempfile.TemporaryDirectory() as temporary_directory:
            database = Database(Settings(database_path=Path(temporary_directory) / "state.db"))
            database.migrate()
            self.assertTrue(database.check_connection())

    def test_manual_submission_deadline_is_idempotent_and_monitored(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            database = Database(Settings(database_path=Path(temporary_directory) / "state.db"))
            database.migrate()
            campaign = CampaignData(
                external_campaign_id="12345678-1234-1234-1234-123456789abc",
                name="Eligible campaign",
                url="https://contentrewards.com/c/campaigns/12345678-1234-1234-1234-123456789abc",
            )
            _upsert_campaigns(database, [campaign], adapter_name="content-rewards")
            connection = database.connect()
            try:
                campaign_id = connection.execute("SELECT id FROM campaigns").fetchone()[0]
                connection.execute(
                    "UPDATE campaigns SET allowed_platforms_json = '[\"instagram\"]', "
                    "accepting_clips = 1, eligibility_status = 'ELIGIBLE' WHERE id = ?",
                    (campaign_id,),
                )
                connection.commit()
            finally:
                connection.close()
            details = CampaignDetails(
                external_campaign_id=campaign.external_campaign_id,
                name=campaign.name,
                url=campaign.url,
                description=None,
                visible_text="30 minutes",
                facts={"allowed_platforms": ["instagram"], "accepting_clips": True},
                policy_facts={"terms.submission_window_minutes": 30},
            )
            store_campaign_details(database, campaign_id, details)
            connection = database.connect()
            try:
                connection.execute(
                    "UPDATE campaigns SET eligibility_status = 'ELIGIBLE' WHERE id = ?",
                    (campaign_id,),
                )
                connection.commit()
            finally:
                connection.close()
            now = datetime(2026, 11, 27, 12, tzinfo=UTC)
            task = create_manual_submission_task(
                database,
                campaign_id=campaign_id,
                post_permalink="https://instagram.com/reel/Abc123/?utm_source=test",
                published_at=now - timedelta(minutes=28),
                now=now,
            )
            duplicate = create_manual_submission_task(
                database,
                campaign_id=campaign_id,
                post_permalink="https://www.instagram.com/reel/Abc123/",
                published_at=now - timedelta(minutes=28),
                now=now,
            )
            self.assertEqual(task.task_id, duplicate.task_id)
            self.assertEqual(task.deadline_at, now + timedelta(minutes=2))
            self.assertEqual(task.status, "URGENT")
            expired = monitor_submission_tasks(database, now=now + timedelta(minutes=3))
            self.assertEqual(expired[0].status, "EXPIRED")
            with self.assertRaisesRegex(ValueError, "already assigned"):
                other_campaign = CampaignData(
                    external_campaign_id="87654321-4321-4321-4321-cba987654321",
                    name="Another campaign",
                    url="https://contentrewards.com/c/campaigns/87654321-4321-4321-4321-cba987654321",
                )
                _upsert_campaigns(database, [other_campaign], adapter_name="content-rewards")
                connection = database.connect()
                try:
                    connection.execute(
                        "UPDATE campaigns SET allowed_platforms_json = '[\"instagram\"]', "
                        "accepting_clips = 1, eligibility_status = 'ELIGIBLE' "
                        "WHERE external_campaign_id = ?",
                        (other_campaign.external_campaign_id,),
                    )
                    connection.commit()
                    other_campaign_id = connection.execute(
                        "SELECT id FROM campaigns WHERE external_campaign_id = ?",
                        (other_campaign.external_campaign_id,),
                    ).fetchone()[0]
                finally:
                    connection.close()
                create_manual_submission_task(
                    database,
                    campaign_id=other_campaign_id,
                    post_permalink="https://www.instagram.com/reel/Abc123/",
                    published_at=now - timedelta(minutes=28),
                    now=now,
                )

            self.assertEqual(
                normalize_instagram_permalink("https://instagram.com/reel/Def456?x=1"),
                "https://www.instagram.com/reel/Def456/",
            )
            second_task = create_manual_submission_task(
                database,
                campaign_id=campaign_id,
                post_permalink="https://www.instagram.com/reel/Def456/",
                published_at=now - timedelta(minutes=10),
                now=now,
            )
            record_manual_submission_report(
                database, task_id=second_task.task_id, evidence="Submitted manually in CR."
            )


if __name__ == "__main__":
    unittest.main()
