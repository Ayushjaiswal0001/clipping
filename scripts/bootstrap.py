"""Initialize or update the configured ClipForge database schema."""

from clipforge.config import Settings
from clipforge.db import Database


def main() -> int:
    settings = Settings.from_env()
    applied = Database(settings).migrate()
    print("Applied: " + (", ".join(applied) if applied else "schema already current"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
