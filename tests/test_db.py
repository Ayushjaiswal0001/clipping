import sqlite3
import tempfile
import unittest
from pathlib import Path

from clipforge.config import Settings
from clipforge.db import Database


class DatabaseTests(unittest.TestCase):
    def test_migrations_create_complete_schema_and_are_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "clipforge.db"
            database = Database(Settings(database_path=path))

            self.assertEqual(database.migrate(), ["001_initial.sql"])
            self.assertEqual(database.migrate(), [])
            self.assertEqual(database.applied_migrations(), ["001_initial.sql"])

            connection = sqlite3.connect(path)
            try:
                tables = {
                    row[0]
                    for row in connection.execute(
                        "SELECT name FROM sqlite_master WHERE type = 'table'"
                    )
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

    def test_connection_health(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            database = Database(Settings(database_path=Path(temporary_directory) / "state.db"))
            self.assertTrue(database.check_connection())


if __name__ == "__main__":
    unittest.main()
