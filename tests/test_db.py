import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from clipforge.config import Settings
from clipforge.db import Database


class DatabaseTests(unittest.TestCase):
    def test_migrations_create_complete_schema_and_are_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "clipforge.db"
            database = Database(Settings(database_path=path))

            self.assertEqual(
                database.migrate(),
                [
                    "001_initial.sql",
                    "002_campaign_discovery.sql",
                    "003_campaign_evaluation.sql",
                    "004_campaign_evidence_and_deadlines.sql",
                    "005_media_processing_and_operations.sql",
                    "006_persistent_media_storage.sql",
                ],
            )
            self.assertEqual(database.migrate(), [])
            self.assertEqual(
                database.applied_migrations(),
                [
                    "001_initial.sql",
                    "002_campaign_discovery.sql",
                    "003_campaign_evaluation.sql",
                    "004_campaign_evidence_and_deadlines.sql",
                    "005_media_processing_and_operations.sql",
                    "006_persistent_media_storage.sql",
                ],
            )

            connection = sqlite3.connect(path)
            try:
                tables = {
                    row[0]
                    for row in connection.execute(
                        "SELECT name FROM sqlite_master WHERE type = 'table'"
                    )
                }
                campaign_columns = {
                    row[1] for row in connection.execute("PRAGMA table_info(campaigns)")
                }
                source_columns = {
                    row[1] for row in connection.execute("PRAGMA table_info(ingested_sources)")
                }
                rendered_columns = {
                    row[1] for row in connection.execute("PRAGMA table_info(rendered_assets)")
                }
            finally:
                connection.close()
            expected = {
                "campaigns",
                "campaign_rules",
                "source_assets",
                "clips",
                "instagram_accounts",
                "posts",
                "submissions",
                "post_metrics",
                "reward_ledger",
                "payout_transactions",
                "jobs",
                "approvals",
                "audit_logs",
                "model_registry",
                "system_settings",
                "storage_assets",
            }
            self.assertTrue(expected.issubset(tables))
            self.assertIn("campaign_url", campaign_columns)
            self.assertIn("discovery_method", campaign_columns)
            self.assertIn("discovery_platform_filter", campaign_columns)
            self.assertIn("eligibility_status", campaign_columns)
            self.assertIn("profitability_components_json", campaign_columns)
            self.assertIn("expiry_status", campaign_columns)
            self.assertIn("accepting_clips", campaign_columns)
            self.assertTrue({"campaign_evidence", "submission_tasks"}.issubset(tables))
            self.assertTrue({"storage_backend", "storage_key"}.issubset(source_columns))
            self.assertTrue({"storage_backend", "storage_key"}.issubset(rendered_columns))

    def test_connection_health(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            database = Database(Settings(database_path=Path(temporary_directory) / "state.db"))
            self.assertTrue(database.check_connection())

    def test_remote_health_uses_turso_serverless_with_configured_credentials(self) -> None:
        connection = Mock()
        connection.execute.return_value.fetchone.return_value = (1,)
        driver = SimpleNamespace(connect=Mock(return_value=connection))
        settings = Settings(
            database_url="libsql://clipforge-example.turso.io",
            database_auth_token="test-token-never-logged",
        )
        database = Database(settings)

        with patch("clipforge.db.importlib.import_module", return_value=driver) as importer:
            self.assertTrue(database.check_connection())

        importer.assert_called_once_with("turso_serverless")
        driver.connect.assert_called_once_with(
            "libsql://clipforge-example.turso.io", auth_token="test-token-never-logged"
        )
        connection.close.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
