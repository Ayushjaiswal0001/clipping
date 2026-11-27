"""Command-line entry point for setup and health checks."""

from __future__ import annotations

import argparse
import logging
import sys

from clipforge import __version__
from clipforge.config import ConfigurationError, Settings
from clipforge.db import Database, DatabaseError
from clipforge.logging import configure_logging

logger = logging.getLogger(__name__)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="clipforge", description="ClipForge Engine foundation CLI"
    )
    parser.add_argument("--version", action="version", version=f"ClipForge {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    config = commands.add_parser("config", help="inspect runtime configuration")
    config_commands = config.add_subparsers(dest="config_command", required=True)
    config_commands.add_parser("check", help="validate environment configuration")

    database = commands.add_parser("db", help="inspect or initialize the database")
    database_commands = database.add_subparsers(dest="db_command", required=True)
    database_commands.add_parser("migrate", help="apply pending SQL migrations")
    database_commands.add_parser("status", help="show database mode and applied migrations")

    commands.add_parser("health", help="check database connectivity and schema state")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run a CLI command and return its process exit code."""
    args = _parser().parse_args(argv)
    try:
        settings = Settings.from_env()
        configure_logging(settings.log_level)
        if args.command == "config" and args.config_command == "check":
            mode = "remote Turso" if settings.uses_remote_database else "local SQLite"
            print(
                "Configuration valid; "
                f"database mode: {mode}; automation switches: disabled by default"
            )
            return 0

        database = Database(settings)
        if args.command == "db" and args.db_command == "migrate":
            applied = database.migrate()
            if applied:
                print("Applied migrations: " + ", ".join(applied))
            else:
                print("Database schema is up to date")
            return 0

        if args.command == "db" and args.db_command == "status":
            versions = database.applied_migrations()
            mode = "remote Turso" if settings.uses_remote_database else "local SQLite"
            print(f"Database mode: {mode}")
            print("Schema: " + (", ".join(versions) if versions else "not initialized"))
            return 0

        if args.command == "health":
            if not database.check_connection():
                print("Database health check failed")
                return 1
            versions = database.applied_migrations()
            if not versions:
                print("Database reachable; schema not initialized. Run `clipforge db migrate`.")
                return 1
            print(f"Database healthy; {len(versions)} migration(s) applied")
            return 0
    except (ConfigurationError, DatabaseError) as exc:
        logger.error("%s", exc)
        return 2
    except Exception as exc:
        logger.exception("Command failed (%s)", type(exc).__name__)
        return 1

    return 2


if __name__ == "__main__":
    sys.exit(main())
