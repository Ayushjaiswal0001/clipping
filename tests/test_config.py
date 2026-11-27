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

    def test_daily_reel_limit_is_bounded(self) -> None:
        with self.assertRaises(ConfigurationError):
            Settings.from_env({"CLIPFORGE_DAILY_REEL_LIMIT": "4"})


if __name__ == "__main__":
    unittest.main()
