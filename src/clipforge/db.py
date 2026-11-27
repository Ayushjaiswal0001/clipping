"""Database connections and versioned migrations for SQLite and Turso."""

from __future__ import annotations

import importlib
import logging
import sqlite3
from pathlib import Path
from typing import Any

from clipforge.config import Settings

logger = logging.getLogger(__name__)
MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "migrations"


class DatabaseError(RuntimeError):
    """Raised when a database cannot be opened or migrated."""


class Database:
    """A short-lived database connection factory.

    Local development uses Python's SQLite driver. GitHub Actions can use the
    Turso serverless DB-API driver so persistent state lives outside the runner.
    """

    def __init__(self, settings: Settings, *, migrations_dir: Path | None = None) -> None:
        self.settings = settings
        self.migrations_dir = migrations_dir or MIGRATIONS_DIR

    def connect(self) -> Any:
        """Open a connection and enable SQLite-compatible foreign keys."""
        if self.settings.uses_remote_database:
            try:
                driver = importlib.import_module("turso_serverless")
            except ImportError as exc:
                raise DatabaseError(
                    "Remote Turso mode requires turso_serverless; install project dependencies"
                ) from exc
            connection = driver.connect(
                self.settings.database_url,
                auth_token=self.settings.database_auth_token,
            )
        else:
            self.settings.database_path.parent.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(self.settings.database_path, timeout=30)
            connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def migrate(self) -> list[str]:
        """Apply unapplied SQL files in filename order; safe to rerun."""
        migration_files = sorted(self.migrations_dir.glob("[0-9][0-9][0-9]_*.sql"))
        if not migration_files:
            raise DatabaseError(f"No SQL migrations found in {self.migrations_dir}")

        connection = self.connect()
        applied: list[str] = []
        try:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations "
                "(version TEXT PRIMARY KEY, applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
            )
            existing = {
                row[0] for row in connection.execute("SELECT version FROM schema_migrations")
            }
            for migration_path in migration_files:
                version = migration_path.name
                if version in existing:
                    continue
                sql = migration_path.read_text(encoding="utf-8")
                for statement in _split_sql_statements(sql):
                    connection.execute(statement)
                connection.execute("INSERT INTO schema_migrations (version) VALUES (?)", (version,))
                connection.commit()
                applied.append(version)
                logger.info("Applied database migration %s", version)
            return applied
        except Exception as exc:
            connection.rollback()
            raise DatabaseError(f"Database migration failed: {type(exc).__name__}") from exc
        finally:
            connection.close()

    def applied_migrations(self) -> list[str]:
        """Return applied migration names, or an empty list before setup."""
        connection = self.connect()
        try:
            exists = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'schema_migrations'"
            ).fetchone()
            if exists is None:
                return []
            return [
                row[0]
                for row in connection.execute(
                    "SELECT version FROM schema_migrations ORDER BY version"
                )
            ]
        finally:
            connection.close()

    def check_connection(self) -> bool:
        """Run a minimal query to verify that the selected database is reachable."""
        connection = self.connect()
        try:
            result = connection.execute("SELECT 1").fetchone()
            return result[0] == 1
        finally:
            connection.close()


def _split_sql_statements(sql: str) -> list[str]:
    """Split this project's migrations, which contain no procedural SQL blocks."""
    return [statement.strip() for statement in sql.split(";") if statement.strip()]
