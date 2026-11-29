# Database and persistence

## Backends

- Local development: Python SQLite, default file `.data/clipforge.db`.
- Remote: `turso_serverless` over HTTP when both `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN` are set. A partial pair is rejected.

`uv run --locked clipforge setup` applies migrations and creates the local DB by default. `clipforge db status`, `health`, and `db probe` report state or perform a persistent write/read-back probe.

## Migrations

`migrations/001_initial.sql` is the M1 baseline schema. Migrations 002–006 add campaign discovery/evidence/deadlines, media, integrations, quotas, jobs, metrics, ledger support, and persistent-media backend/key fields. The migration runner applies ordered SQL files once and records the filename in `schema_migrations`; rerunning is idempotent. Migrations are forward-only; no automatic down migration is supplied. Back up the database before future schema changes.

Dates are stored as UTC ISO strings where application code writes them. Foreign keys are enabled by the connection factory. Unique keys provide dedupe for campaign provider IDs, media hashes, jobs, posts and ledger identities where applicable.

Quota event writes and queue claims use `BEGIN IMMEDIATE` so concurrent local workers serialize the read-then-write capacity check. Failure, stale-job recovery, and render/transcription locks also guard their state transitions. Concurrent quota and queue-claim tests pass on SQLite. These transaction and recovery guarantees have not been exercised against Turso in this environment.

`clipforge jobs enqueue-transcription <source-id>` creates an idempotent `transcribe` job, and `clipforge jobs work` executes one due job. The worker's explicit handler allowlist currently contains only CPU transcription; unsupported types are dead-lettered instead of being silently acknowledged. Errors persist only exception classes, and stale recovery honors an unexpired lock owned by the running queue job. The old claim-only CLI path was removed because it could strand work in `RUNNING`. Install the optional processing dependencies before running the worker. This is locally tested, not yet hosted or verified against Turso.

## Remote Turso setup

The current official [Python Quickstart](https://docs.turso.tech/sdk/python/quickstart) recommends `turso_serverless` for direct remote database access from stateless/serverless jobs and documents the same URL/token environment variables used here. The repository code is wired to that DB-API driver. Only SQLite has been verified against a live database because there is no Turso account/database credential in this environment.

To create credentials, first sign in to Turso and create a database you control. The current documentation describes `turso db create`, `turso db show --url`, and `turso db tokens create`. Store the resulting URL and token only as repository Actions secrets named `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN`; never commit them or place them in shell arguments.

After configuring the secrets, run `turso-smoke.yml`. It performs `clipforge db probe`, which writes and reads a marker in the remote database. Then run campaign discovery and verify it is visible in a later workflow run. Current Actions secret listing is empty, so these steps are not yet possible.

## Persistent-media limitation

Source and rendered assets can be configured to use the S3-compatible storage backend described in [media storage](media-storage.md), but no provider endpoint, bucket, or credentials are configured. GitHub-hosted runners are ephemeral; a Turso database alone does not persist media. Cross-workflow media recovery therefore remains unverified. Never treat a path from one runner as available on another.
