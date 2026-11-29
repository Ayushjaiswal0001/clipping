import unittest
from pathlib import Path

from clipforge.config import ConfigurationError, Settings


class SettingsTests(unittest.TestCase):
    def test_defaults_disable_all_automation(self) -> None:
        settings = Settings.from_env({}, project_root=Path("/tmp/clipforge"))
        self.assertFalse(settings.discovery_enabled)
        self.assertFalse(settings.production_enabled)
        self.assertFalse(settings.publishing_enabled)
        self.assertFalse(settings.analytics_enabled)
        self.assertFalse(settings.submission_enabled)
        self.assertEqual(settings.daily_reel_limit, 3)

    def test_database_credentials_must_be_configured_together(self) -> None:
        with self.assertRaises(ConfigurationError):
            Settings.from_env({"TURSO_DATABASE_URL": "libsql://example.turso.io"})

    def test_bool_values_are_strict(self) -> None:
        with self.assertRaises(ConfigurationError):
            Settings.from_env({"CLIPFORGE_PUBLISHING_ENABLED": "sometimes"})

    def test_secret_is_omitted_from_repr(self) -> None:
        settings = Settings.from_env(
            {
                "TURSO_DATABASE_URL": "libsql://example.turso.io",
                "TURSO_AUTH_TOKEN": "do-not-print-this",
            }
        )
        self.assertNotIn("do-not-print-this", repr(settings))

    def test_database_token_rejects_header_whitespace_without_echoing_secret(self) -> None:
        secret_with_line_break = "header-token\n"
        with self.assertRaisesRegex(ConfigurationError, "visible ASCII on one line") as error:
            Settings.from_env(
                {
                    "TURSO_DATABASE_URL": "libsql://example.turso.io",
                    "TURSO_AUTH_TOKEN": secret_with_line_break,
                }
            )
        self.assertNotIn("header-token", str(error.exception))

    def test_database_token_rejects_duplicate_bearer_prefix_without_echoing_secret(self) -> None:
        token = "Bearer do-not-print-this"
        with self.assertRaisesRegex(ConfigurationError, "without a Bearer prefix") as error:
            Settings.from_env(
                {
                    "TURSO_DATABASE_URL": "libsql://example.turso.io",
                    "TURSO_AUTH_TOKEN": token,
                }
            )
        self.assertNotIn(token, str(error.exception))

    def test_database_token_rejects_wrapping_quotes_without_echoing_secret(self) -> None:
        token = '"do-not-print-this"'
        with self.assertRaisesRegex(ConfigurationError, "wrapping quotation marks") as error:
            Settings.from_env(
                {
                    "TURSO_DATABASE_URL": "libsql://example.turso.io",
                    "TURSO_AUTH_TOKEN": token,
                }
            )
        self.assertNotIn(token, str(error.exception))

    def test_database_token_rejects_non_ascii_without_echoing_secret(self) -> None:
        token = "do-not-print-thís"
        with self.assertRaisesRegex(ConfigurationError, "visible ASCII on one line") as error:
            Settings.from_env(
                {
                    "TURSO_DATABASE_URL": "libsql://example.turso.io",
                    "TURSO_AUTH_TOKEN": token,
                }
            )
        self.assertNotIn(token, str(error.exception))

    def test_daily_reel_limit_is_bounded(self) -> None:
        with self.assertRaises(ConfigurationError):
            Settings.from_env({"CLIPFORGE_DAILY_REEL_LIMIT": "4"})

    def test_r2_settings_require_complete_https_configuration_and_hide_secrets(self) -> None:
        with self.assertRaises(ConfigurationError):
            Settings.from_env({"CLIPFORGE_MEDIA_STORAGE_BACKEND": "r2"})
        settings = Settings.from_env(
            {
                "CLIPFORGE_MEDIA_STORAGE_BACKEND": "r2",
                "CLIPFORGE_S3_ENDPOINT_URL": "https://account.r2.cloudflarestorage.com",
                "CLIPFORGE_S3_BUCKET": "clipforge-media",
                "CLIPFORGE_S3_ACCESS_KEY_ID": "access-key-not-for-output",
                "CLIPFORGE_S3_SECRET_ACCESS_KEY": "secret-key-not-for-output",
            }
        )
        self.assertEqual(settings.media_storage_backend, "r2")
        self.assertNotIn("access-key-not-for-output", repr(settings))
        self.assertNotIn("secret-key-not-for-output", repr(settings))

    def test_r2_rejects_insecure_endpoints_and_unselected_credentials(self) -> None:
        with self.assertRaises(ConfigurationError):
            Settings.from_env(
                {
                    "CLIPFORGE_MEDIA_STORAGE_BACKEND": "r2",
                    "CLIPFORGE_S3_ENDPOINT_URL": "http://account.r2.cloudflarestorage.com",
                    "CLIPFORGE_S3_BUCKET": "clipforge-media",
                    "CLIPFORGE_S3_ACCESS_KEY_ID": "access",
                    "CLIPFORGE_S3_SECRET_ACCESS_KEY": "secret",
                }
            )
        with self.assertRaises(ConfigurationError):
            Settings.from_env({"CLIPFORGE_S3_SECRET_ACCESS_KEY": "secret"})


if __name__ == "__main__":
    unittest.main()
