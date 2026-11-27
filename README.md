# ClipForge Engine

ClipForge is being built in milestones. This repository currently contains the M0 audit and M1 application foundation. It does not yet discover campaigns, process video, submit campaign entries, or publish Instagram Reels.

## Current state

- M0 repository audit: complete. The supplied workspace was empty and had no Git repository or existing implementation.
- M1 foundation: configuration, safe logging, local/Turso database connection, initial schema migration, CLI, and CI are implemented.
- Intended Instagram destination: `@clipnest7876` (`https://www.instagram.com/clipnest7876/`). This identifies the target account only; no account authorization or publishing integration exists yet.
- Publishing, discovery, production, analytics, dashboard, and campaign adapters are not implemented. Publishing and all other automation switches default to disabled.

See [docs/m0-audit.md](docs/m0-audit.md) for the audit record and [SECURITY.md](SECURITY.md) for security boundaries.

## Requirements

- Python 3.12
- `uv`

The local SQLite database is used when `TURSO_DATABASE_URL` is unset. For a remote Turso database, set both `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN`; the application fails closed if only one is set. Database credentials are read from the environment and are never written to the application tables.

## Set up locally

```powershell
uv sync --extra dev
uv run clipforge config check
uv run clipforge db migrate
uv run clipforge db status
uv run python -m unittest discover -s tests -v
uv run ruff check .
```

By default, local state is stored at `.data/clipforge.db`. Override this with `CLIPFORGE_DATABASE_PATH`.

## Runtime switches

All automation switches default to `false`:

| Variable | Default | Current scope |
|---|---:|---|
| `CLIPFORGE_DISCOVERY_ENABLED` | `false` | Reserved for M2 |
| `CLIPFORGE_PRODUCTION_ENABLED` | `false` | Reserved for M3/M4 |
| `CLIPFORGE_PUBLISHING_ENABLED` | `false` | Reserved for M5 |
| `CLIPFORGE_ANALYTICS_ENABLED` | `false` | Reserved for M7 |
| `CLIPFORGE_SUBMISSION_ENABLED` | `false` | Reserved for M6 |
| `CLIPFORGE_DAILY_REEL_LIMIT` | `3` | Configuration only; publishing is not implemented |

The flags are configuration safeguards, not claims that those workflows exist. Do not enable a switch until its milestone is implemented and verified.

## CLI

- `clipforge config check` validates environment configuration without printing credentials.
- `clipforge db migrate` applies versioned SQL migrations.
- `clipforge db status` reports the selected database mode and applied schema versions.
- `clipforge health` verifies connectivity and whether the initial schema is present.

The database migration is idempotent and can be safely rerun after an interrupted setup. CI runs unit tests and Ruff with read-only repository permissions and does not receive production secrets.

## Milestones

The next planned milestone is M2: implement and verify the first campaign discovery adapter using only a platform-supported integration method.
