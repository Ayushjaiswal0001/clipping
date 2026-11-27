import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from clipforge.campaigns.base import CampaignData
from clipforge.campaigns.discovery import _upsert_campaigns
from clipforge.config import Settings
from clipforge.db import Database
from clipforge.oauth import (
    REQUIRED_INSTAGRAM_SCOPES,
    MetaOAuth,
    OAuthConfig,
    OAuthError,
    OAuthGrant,
    TokenVault,
)
from clipforge.publishing import InstagramPublisher, MetaAPIError, PublishingBlocked


class OAuthTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Database(Settings(database_path=Path(self.temp.name) / "db.sqlite"))
        self.database.migrate()
        self.now = datetime(2026, 11, 27, 12, tzinfo=UTC)
        self.config = OAuthConfig(
            client_id="123456",
            client_secret="secret-value",
            redirect_uri="https://example.test/meta/callback",
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_state_is_random_expiring_bound_to_redirect_and_single_use(self):
        oauth = MetaOAuth(self.database, self.config)
        url, state = oauth.build_authorization_url(now=self.now)
        query = parse_qs(urlsplit(url).query)
        self.assertEqual(query["response_type"], ["code"])
        self.assertEqual(query["redirect_uri"], [self.config.redirect_uri])
        self.assertEqual(set(query["scope"][0].split(",")), REQUIRED_INSTAGRAM_SCOPES)
        self.assertEqual(oauth.consume_state(state, now=self.now), self.config.redirect_uri)
        with self.assertRaisesRegex(OAuthError, "already used"):
            oauth.consume_state(state, now=self.now)

        _, expired = oauth.build_authorization_url(now=self.now)
        with self.assertRaisesRegex(OAuthError, "expired"):
            oauth.consume_state(expired, now=self.now + timedelta(minutes=11))

    def test_oauth_configuration_rejects_non_numeric_app_id_and_untrusted_redirect(self):
        with self.assertRaisesRegex(OAuthError, "numeric string"):
            MetaOAuth(
                self.database,
                OAuthConfig("app-id", "https://example.test/callback"),
            )
        with self.assertRaisesRegex(OAuthError, "HTTPS or localhost"):
            MetaOAuth(
                self.database,
                OAuthConfig("123456", "http://localhost.attacker.test/callback"),
            )

    def test_callback_verifies_target_and_granted_scopes(self):
        responses = [
            {
                "data": [
                    {
                        "access_token": "short-lived-token",
                        "user_id": "instagram-user-1",
                        "permissions": ",".join(sorted(REQUIRED_INSTAGRAM_SCOPES)),
                    }
                ]
            },
            {"access_token": "top-secret-token", "expires_in": 5184000, "token_type": "bearer"},
            {
                "data": [
                    {
                        "user_id": "instagram-user-1",
                        "username": "clipnest7876",
                        "account_type": "Business",
                    }
                ]
            },
        ]
        calls = []

        def transport(method, url, params, token):
            calls.append((method, url, params, token))
            return responses.pop(0)

        oauth = MetaOAuth(self.database, self.config, transport=transport)
        _, state = oauth.build_authorization_url(now=self.now)
        grant = oauth.exchange_code(code="test-code", state=state, now=self.now)
        self.assertEqual(grant.username, "clipnest7876")
        self.assertEqual(grant.expires_at, self.now + timedelta(seconds=5184000))
        self.assertEqual(grant.account_type, "BUSINESS")
        self.assertEqual(calls[1][1], "https://graph.instagram.com/access_token")
        self.assertEqual(calls[1][2]["grant_type"], "ig_exchange_token")
        self.assertEqual(calls[1][3], "short-lived-token")

        vault = TokenVault(TokenVault.generate_key())
        credential_id = oauth.store_verified_grant(grant, vault=vault, now=self.now)
        credential = vault.get_credential(self.database, credential_id, now=self.now)
        self.assertEqual(credential.access_token, "top-secret-token")
        connection = self.database.connect()
        try:
            ciphertext = connection.execute(
                "SELECT token_ciphertext FROM oauth_credentials WHERE id = ?",
                (credential_id,),
            ).fetchone()[0]
        finally:
            connection.close()
        self.assertNotIn("top-secret-token", ciphertext)
        self.assertNotIn("top-secret-token", repr(credential))

    def test_callback_rejects_unverified_scope_or_wrong_account(self):
        def no_scopes(method, url, params, token):
            if method == "POST":
                return {"data": [{"access_token": "token", "user_id": "1"}]}
            raise AssertionError("missing permissions must stop before further requests")

        oauth = MetaOAuth(self.database, self.config, transport=no_scopes)
        _, state = oauth.build_authorization_url(now=self.now)
        with self.assertRaisesRegex(OAuthError, "did not verify"):
            oauth.exchange_code(code="code", state=state, now=self.now)

        def wrong_account(method, url, params, token):
            if method == "POST":
                return {
                    "data": [
                        {
                            "access_token": "short-token",
                            "user_id": "1",
                            "permissions": ",".join(REQUIRED_INSTAGRAM_SCOPES),
                        }
                    ]
                }
            if url.endswith("/access_token"):
                return {"access_token": "long-token", "expires_in": 5184000}
            return {
                "data": [
                    {
                        "user_id": "1",
                        "username": "someone-else",
                        "account_type": "Business",
                    }
                ]
            }

        oauth = MetaOAuth(self.database, self.config, transport=wrong_account)
        _, state = oauth.build_authorization_url(now=self.now)
        with self.assertRaisesRegex(OAuthError, "does not match"):
            oauth.exchange_code(code="code", state=state, now=self.now)

    def test_secret_fields_are_not_in_repr_and_expired_tokens_are_rejected(self):
        vault = TokenVault(TokenVault.generate_key())
        oauth = MetaOAuth(self.database, self.config)
        self.assertNotIn("secret-value", repr(self.config))
        grant = OAuthGrant(
            "expired-token",
            "old-user",
            "clipnest7876",
            tuple(REQUIRED_INSTAGRAM_SCOPES),
            "Bearer",
            datetime.now(UTC) + timedelta(days=1),
            "BUSINESS",
        )
        credential_id = oauth.store_verified_grant(grant, vault=vault)
        connection = self.database.connect()
        try:
            connection.execute(
                "UPDATE oauth_credentials SET expires_at = ? WHERE id = ?",
                ((datetime.now(UTC) - timedelta(seconds=1)).isoformat(), credential_id),
            )
            connection.commit()
        finally:
            connection.close()
        with self.assertRaisesRegex(OAuthError, "expired or revoked"):
            vault.get_credential(self.database, credential_id)

    def test_refresh_uses_documented_endpoint_and_rotates_expiry(self):
        calls = []

        def transport(method, url, params, token):
            calls.append((method, url, params, token))
            return {"access_token": "refreshed-token", "expires_in": 5184000}

        oauth = MetaOAuth(self.database, self.config, transport=transport)
        old = OAuthGrant(
            "old-token",
            "instagram-user-1",
            "clipnest7876",
            tuple(REQUIRED_INSTAGRAM_SCOPES),
            "Bearer",
            self.now + timedelta(days=20),
            "BUSINESS",
            self.now - timedelta(hours=25),
        )
        refreshed = oauth.refresh_long_lived_grant(old, now=self.now)
        self.assertEqual(calls[0][1], "https://graph.instagram.com/refresh_access_token")
        self.assertEqual(calls[0][2], {"grant_type": "ig_refresh_token"})
        self.assertEqual(calls[0][3], "old-token")
        self.assertEqual(refreshed.expires_at, self.now + timedelta(seconds=5184000))
        self.assertEqual(refreshed.account_type, "BUSINESS")

    def test_refresh_requires_token_age_and_updates_encrypted_stored_grant(self):
        vault = TokenVault(TokenVault.generate_key())
        current_grant = OAuthGrant(
            "old-token",
            "instagram-user-1",
            "clipnest7876",
            tuple(REQUIRED_INSTAGRAM_SCOPES),
            "Bearer",
            self.now + timedelta(days=30),
            "BUSINESS",
        )
        oauth = MetaOAuth(self.database, self.config)
        credential_id = oauth.store_verified_grant(current_grant, vault=vault, now=self.now)
        calls = []

        def transport(method, url, params, token):
            calls.append((method, url, params, token))
            return {"access_token": "rotated-token", "expires_in": 5184000}

        refresher = MetaOAuth(self.database, self.config, transport=transport)
        with self.assertRaisesRegex(OAuthError, "at least 24 hours old"):
            refresher.refresh_stored_credential(
                self.database,
                credential_id,
                vault=vault,
                now=self.now + timedelta(hours=23),
            )
        self.assertEqual(calls, [])
        refreshed_id = refresher.refresh_stored_credential(
            self.database,
            credential_id,
            vault=vault,
            now=self.now + timedelta(hours=25),
        )
        self.assertEqual(refreshed_id, credential_id)
        self.assertEqual(calls[0][1], "https://graph.instagram.com/refresh_access_token")
        self.assertEqual(
            vault.get_credential(
                self.database,
                credential_id,
                now=self.now + timedelta(hours=25),
            ).access_token,
            "rotated-token",
        )


class PublishingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.database = Database(Settings(database_path=root / "db.sqlite"))
        self.database.migrate()
        campaign = CampaignData(
            external_campaign_id="12345678-1234-1234-1234-123456789abc",
            name="Verified mock campaign",
            url="https://contentrewards.com/c/campaigns/12345678-1234-1234-1234-123456789abc",
        )
        _upsert_campaigns(self.database, [campaign], adapter_name="content-rewards")
        connection = self.database.connect()
        self.account_id = "account-1"
        self.campaign_id = connection.execute("SELECT id FROM campaigns").fetchone()[0]
        self.source_id = "source-1"
        self.candidate_id = "candidate-1"
        self.render_job_id = "render-job-1"
        self.asset_id = "asset-1"
        connection.execute(
            "INSERT INTO instagram_accounts (id, external_user_id, username, account_type, "
            "authorization_status, authorized_at) "
            "VALUES (?, ?, ?, 'PROFESSIONAL', 'AUTHORIZED', ?)",
            (self.account_id, "instagram-user-1", "clipnest7876", datetime.now(UTC).isoformat()),
        )
        connection.execute(
            "INSERT INTO ingested_sources (id, sha256, original_name, storage_path, media_type, "
            "file_size_bytes, duration_seconds, width, height, has_audio, authorization_status, "
            "authorization_evidence) "
            "VALUES (?, ?, ?, ?, 'video', 1, 8, 640, 360, 1, 'AUTHORIZED', ?)",
            (
                self.source_id,
                "a" * 64,
                "sample.mp4",
                str(root / "sample.mp4"),
                "owned synthetic test",
            ),
        )
        connection.execute(
            "INSERT INTO clip_candidates (id, source_id, start_seconds, end_seconds, "
            "transcript_text, score, score_components_json, quality_status) "
            "VALUES (?, ?, 0, 8, 'Stop scrolling. This is a complete test sentence.', "
            "80, '{}', 'READY')",
            (self.candidate_id, self.source_id),
        )
        connection.execute(
            "INSERT INTO render_jobs (id, candidate_id, status, output_path) "
            "VALUES (?, ?, 'SUCCEEDED', ?)",
            (self.render_job_id, self.candidate_id, str(root / "render.mp4")),
        )
        connection.execute(
            "INSERT INTO rendered_assets (id, render_job_id, storage_path, sha256, "
            "file_size_bytes, "
            "width, height, duration_seconds, video_codec, audio_codec, frame_rate, "
            "subtitle_burned_in, validated_at) VALUES (?, ?, ?, ?, 1000, 1080, 1920, 8, 'h264', "
            "'aac', 30, 1, ?)",
            (
                self.asset_id,
                self.render_job_id,
                str(root / "render.mp4"),
                "b" * 64,
                datetime.now(UTC).isoformat(),
            ),
        )
        connection.execute(
            "UPDATE campaigns SET eligibility_status = 'ELIGIBLE', accepting_clips = 1, "
            "expiry_status = 'UNEXPIRED', lifecycle_status = 'ACTIVE', "
            "rights_verification_status = 'VERIFIED' WHERE id = ?",
            (self.campaign_id,),
        )
        connection.execute(
            "UPDATE system_settings SET value_json = 'false' WHERE key = 'global_kill_switch'"
        )
        connection.commit()
        connection.close()
        self.vault = TokenVault(TokenVault.generate_key())
        self.oauth = MetaOAuth(
            self.database,
            OAuthConfig("123456", "https://example.test/callback"),
        )
        self.credential_id = self.oauth.store_verified_grant(
            OAuthGrant(
                "secret-token",
                "instagram-user-1",
                "clipnest7876",
                tuple(REQUIRED_INSTAGRAM_SCOPES),
                "Bearer",
                datetime.now(UTC) + timedelta(days=30),
                "BUSINESS",
            ),
            vault=self.vault,
        )
        self.settings = Settings(
            database_path=root / "db.sqlite",
            publishing_enabled=True,
            daily_reel_limit=3,
        )
        self.publisher = InstagramPublisher(
            self.database,
            self.settings,
            self.vault,
            transport=self._fake_transport,
            sleep=lambda _: None,
        )
        self.publisher.approve_candidate(
            self.candidate_id,
            actor="unit-test-reviewer",
            evidence="Synthetic authorized test material passed mock review.",
        )
        self.calls = []

    def tearDown(self):
        self.temp.cleanup()

    def _fake_transport(self, method, url, parameters, access_token):
        self.calls.append((method, url, parameters))
        if method == "POST" and url.endswith("/media"):
            return {"id": "container-1"}
        if method == "GET" and url.endswith("/container-1"):
            return {"status_code": "FINISHED"}
        if method == "POST" and url.endswith("/media_publish"):
            return {"id": "media-1"}
        if method == "GET" and url.endswith("/media-1"):
            return {
                "id": "media-1",
                "permalink": "https://www.instagram.com/reel/mock123/",
            }
        raise AssertionError(f"Unexpected mock API request: {method} {url}")

    def _arguments(self):
        return {
            "account_id": self.account_id,
            "campaign_id": self.campaign_id,
            "candidate_id": self.candidate_id,
            "rendered_asset_id": self.asset_id,
            "credential_id": self.credential_id,
            "media_url": "https://media.example.test/reel.mp4",
            "caption": "A test caption",
            "max_poll_attempts": 1,
            "poll_interval_seconds": 0,
        }

    def test_dry_run_never_calls_meta_and_publishing_success_is_idempotent(self):
        dry = self.publisher.publish_candidate(**self._arguments(), dry_run=True)
        self.assertEqual(dry.status, "DRY_RUN")
        self.assertEqual(self.calls, [])
        published = self.publisher.publish_candidate(**self._arguments(), dry_run=False)
        self.assertEqual(published.status, "PUBLISHED")
        self.assertEqual(published.permalink, "https://www.instagram.com/reel/mock123/")
        call_count = len(self.calls)
        duplicate = self.publisher.publish_candidate(**self._arguments(), dry_run=False)
        self.assertEqual(duplicate.status, "PUBLISHED")
        self.assertEqual(len(self.calls), call_count)
        self.assertEqual(call_count, 4)
        self.assertNotIn("secret-token", repr(published))

    def test_settings_kill_switch_approval_and_public_media_gates_fail_closed(self):
        with self.assertRaisesRegex(PublishingBlocked, "HTTPS-hosted"):
            self.publisher.publish_candidate(
                **{**self._arguments(), "media_url": "http://127.0.0.1/media.mp4"},
                dry_run=True,
            )
        connection = self.database.connect()
        try:
            connection.execute(
                "UPDATE system_settings SET value_json = 'true' WHERE key = 'global_kill_switch'"
            )
            connection.commit()
        finally:
            connection.close()
        with self.assertRaisesRegex(PublishingBlocked, "kill switch"):
            self.publisher.publish_candidate(**self._arguments(), dry_run=False)
        self.assertEqual(self.calls, [])

        connection = self.database.connect()
        try:
            connection.execute(
                "UPDATE system_settings SET value_json = 'false' WHERE key = 'global_kill_switch'"
            )
            connection.execute("DELETE FROM approvals WHERE entity_id = ?", (self.candidate_id,))
            connection.commit()
        finally:
            connection.close()
        with self.assertRaisesRegex(PublishingBlocked, "human publishing approval"):
            self.publisher.publish_candidate(**self._arguments(), dry_run=True)

    def test_get_requests_retry_transient_failures_but_post_never_retries(self):
        calls = []

        def flaky_get(method, url, params, token):
            calls.append(method)
            if len(calls) < 3:
                raise MetaAPIError("SERVER_ERROR")
            return {"status_code": "FINISHED"}

        self.publisher.transport = flaky_get
        response = self.publisher._api_request(
            "publication-read-retry",
            "GET",
            "https://graph.instagram.com/v27.0/container",
            {},
            "mock-token",
        )
        self.assertEqual(response, {"status_code": "FINISHED"})
        self.assertEqual(calls, ["GET", "GET", "GET"])

        calls.clear()

        def ambiguous_post(method, url, params, token):
            calls.append(method)
            raise MetaAPIError("NETWORK_OR_RESPONSE_UNKNOWN")

        self.publisher.transport = ambiguous_post
        with self.assertRaises(MetaAPIError):
            self.publisher._api_request(
                "publication-write-no-retry",
                "POST",
                "https://graph.instagram.com/v27.0/media_publish",
                {},
                "mock-token",
            )
        self.assertEqual(calls, ["POST"])


if __name__ == "__main__":
    unittest.main()
