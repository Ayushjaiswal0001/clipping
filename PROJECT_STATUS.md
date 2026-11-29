# CLIPFORGE — Project Status & Completion Tracker

Last reviewed: 29 November 2026 (Asia/Calcutta)
Evidence: [autonomous execution log](docs/AUTONOMOUS_EXECUTION_LOG.md), [production acceptance](docs/PRODUCTION_ACCEPTANCE.md), and dated media reports.

## Decision

**Not production ready.** Turso is now **VERIFIED IN CLOUD**: smoke runs `46287889034` and `46288197371` passed independently on `main` at `fca2c7202a4639971a5fe406e0db9db264e639df`, including migrations, remote read/write marker, and cross-run persistence. The token secret metadata updated at `17:01:18Z`, before those successful runs. Tigris remains **BLOCKED**: the only observed storage probe `46282570552` returned 403 at initial `HeadObject`; the four storage secret timestamps remain unchanged from `14:38–14:39Z`. No later scoped-key attachment is evidenced. The worker was not dispatched, and no media cloud run occurred. The bucket remains private with ACLs disabled; publishing and campaign actions remain disabled.

## Repository and GitHub

- Remote: https://github.com/Ayushjaiswal0001/clipping (private, default branch main).
- GitHub access is restricted to `Ayushjaiswal0001`. The exact remote is `https://github.com/Ayushjaiswal0001/clipping.git`; this checkpoint removed inherited token overrides and verified `gh api user` as `Ayushjaiswal0001`, repository push permission `true`, and local `main` = fetched `origin/main` = `fca2c7202a4639971a5fe406e0db9db264e639df`. No other account was used. No force-push was used.
- All eight workflows are active, actions are enabled, permissions are contents:read, and external actions are pinned to full SHAs. Owner-scoped metadata confirms all six repository secret names for Turso and Tigris; secret values were not read. Repository variables remain empty. A new opt-in storage preflight in `operations-recovery.yml` uses the existing storage adapter; the transcription worker now requires both DB recovery and storage-preflight success. The worker remains undispatched.
- Hosted CI `46280613395` passed 120 tests, Ruff lint, and formatting on the earlier repair commit. More recent Turso smoke runs `46287889034` and `46288197371` both passed: actual run logs report a remote durable marker read after write across connections; the first applied migrations 001–006, and the second independently read the durable marker without rerunning migrations. Tigris run `46282570552` remains the only storage result and failed its initial `HeadObject` with 403 before upload. No object has passed upload/download/deletion. Earlier synthetic media and publishing dry-run results remain unchanged. The local 121-test evidence is prior; this documentation-only checkpoint did not rerun it.
- Owner billing UI previously showed GitHub Free `$0.10 / $12.00` included compute and `$0` billable Actions spend before the two Turso runs; the post-run meter could not be refreshed in this checkpoint. No paid overage, payment method, upgrade, or budget change was performed. The Tigris usage snapshot remains the owner-supplied `$0.00` view from before the 403 probe; that probe made no object mutation. Branch-protection inspection remains unavailable (HTTP 403).
- The latest scheduled Operations run (`46237424369`) was skipped with zero job steps and no logs. Implementation commits use GitHub's `[skip ci]` marker; scheduled workflows remain guarded because `CLIPFORGE_AUTOMATION_ENABLED` is not configured.

## Verification completed locally

- 109 unit and integration tests passed, including the composed synthetic pipeline, idempotent transcription enqueue/worker execution, transient retry/dead-letter handling, secret-safe error recording, and recovery that respects active worker locks.
- Ruff lint and format checks, `uv lock --check`, Python compileall, and `git diff --check` passed after the latest implementation changes.
- After this repair, the full local suite passes 120 tests, including safe rejection of whitespace, non-ASCII, Bearer-prefixed and quoted tokens and explicit `HeadObject` diagnostics. Ruff lint/format, `uv lock --check`, compileall and `git diff --check` also pass. Hosted CI `46278006674` passed 117 before this focused repair. Live Turso and Tigris operations remain unverified.
- Same-day acceleration checkpoint reran `uv lock --check`, Ruff lint, Ruff format, and locked all-groups/all-extras dependency audits; OSV and PyPI reported no known vulnerabilities. The test suite was not repeated because no code changed.
- Fresh `pip-audit` 2.10.1 checks against OSV and PyPI reported no known vulnerabilities for the all-extras/all-groups locked environment; no dependency changed.
- High-confidence credential-pattern scan was clean.
- Local CLI config check, doctor, database health, and publishing dry-run passed. The publishing dry-run sent no Meta request.
- Cloud credentials were checked without printing values: Turso URL/token, all `CLIPFORGE_S3_*` connection settings, and the CLI's `CLIPFORGE_META_APP_ID`, `CLIPFORGE_META_APP_SECRET`, `CLIPFORGE_META_REDIRECT_URI`, and `CLIPFORGE_TOKEN_ENCRYPTION_KEY` are absent. Turso, Wrangler, and AWS CLIs/config sessions were unavailable.
- Latest local verification after Meta request-token hardening: all 121 tests passed in 44.101 seconds; Ruff lint, Ruff format, `uv lock --check`, Python compileall, and `git diff --check` passed. Regular Meta Graph requests now use Authorization bearer headers; test transports remain mocked. No cloud workflow was rerun because Turso secret metadata had not changed since the failed run and the Actions usage meter was not refreshed.

## Milestones

### M0–M1: foundation — VERIFIED LOCALLY

Typed configuration, SQLite, Turso driver integration, migrations, CLI health, redaction, disabled-by-default automation, and CI foundation are implemented. Remote Turso authentication, migrations, read/write transaction, and persistence across two hosted smoke runs are verified in cloud; this does not verify the separate storage or worker paths.

### M2: campaign intelligence — VERIFIED LOCALLY

- Read-only Content Rewards discovery supports the current public card labels View, Show, and Preview. It safely avoids assigning reward values from shared multi-campaign containers.
- A 29 November read-only adapter refresh returned 73 public cards but extracted no payout or allowed-platform fields; all 73 snapshot records remain `UNKNOWN` and unscored. A separate official public-page check found one campaign's displayed rate, platforms, cap, and remaining budget; that does not establish hidden requirements, account eligibility, or source rights. All campaigns remain `UNRANKED`; see [the dated evidence snapshot](docs/campaign-review-2026-11-29.md).
- Current Creator Terms confirm general fee mechanics, and the public detail page exposes one campaign's advertised rate and cap. Its hidden requirements, owner eligibility, qualifying views, payout, remaining budget durability, and payout reliability remain unverified. All campaigns stay `UNRANKED`.
- No campaign was joined and no content was submitted.

### M3: source ingestion — VERIFIED LOCALLY

Hashing, metadata, rights records, deduplication, quotas, and local recovery are tested. The 20.05-second USGS excerpt remains `PENDING`. A separate full Sintel source was authorized for commercial copyright reuse under Blender Foundation's CC BY 3.0 terms with attribution; its local source hash and provenance are recorded in [the 29 November media report](docs/real-media-verification-2026-11-29.md). No live cloud ingestion was possible.

### M4: AI clipping — VERIFIED LOCALLY

CPU faster-whisper small INT8 produced 9 English segments and 42 word timings from the USGS excerpt. On Sintel it produced 11 English segments and 60 word timestamps; scene detection found 90 intervals and silence detection found 130 intervals totaling 193.101 seconds. Default 15–60-second candidate generation yielded none, while the 2–15-second QA window yielded five heuristic `READY` candidates. Three outputs were retained after rendering, integrity, subtitle, crop, audio and synchronization checks. The static center crop is visually mixed on this widescreen source and does not provide automatic editorial approval.

### M5: rendering — VERIFIED LOCALLY

The selected USGS 4.33-second sample rendered as 1080×1920, 30 FPS H.264/AAC, 2,966,507 bytes. Its rights remain `PENDING`, and `publishing_ready=false`. Three separate Sintel outputs passed technical validation at 1080×1920/30 FPS H.264/AAC, with zero detected black frames and 13 ms audio/video duration differences. All three hashes match their database records and each has an attribution sidecar. New renders require an explicit persisted editorial review approval; heuristic `READY` is only a shortlist status. The clips have not been posted and still need campaign-specific clearance. The earlier NASA results and their `PENDING` rights status remain in [the 28 November report](docs/real-media-verification-2026-11-28.md).

### M6–M7: publishing and submissions — OWNER ACTION REQUIRED

Meta app/account authorization is absent. Publishing remains disabled. Campaign submissions remain manual; no join, post, or submission was performed.

### M8: operations — VERIFIED LOCALLY

Jobs, quotas, recovery, reporting, and workflow definitions exist. The local worker idempotently queues and executes CPU transcription jobs, stores safe retry/dead-letter outcomes, and protects active work from stale recovery. Direct transcription retains its 24-hour lock; queued-worker transcription uses an 8-hour lease, two hours beyond the hosted job's six-hour timeout. The database gate is now verified in cloud, but the worker remains undispatched until the separate Tigris storage probe succeeds. Cloud retries, heartbeat, stale-lease recovery, and durable job state remain unverified.

### M9: GitHub synchronization and CI — VERIFIED IN CLOUD

The latest verified local and remote `main` before this documentation update was `fca2c7202a4639971a5fe406e0db9db264e639df`; the two successful Turso smoke runs used that commit. Owner identity and repository push permission were verified in this checkpoint. Storage acceptance is still gated on least-privilege Tigris key configuration.

### M10: production acceptance — BLOCKED

Remote Turso persistence is verified. Real Tigris object upload/download, hosted transcription and recovery, and a real-media cloud run remain open; campaign eligibility/payout evidence, campaign-specific use approval, and Meta authorization also remain open. Sintel source copyright is authorized with attribution; the clip outputs are not cleared for any campaign.

## External blockers

1. Tigris: replace the broad all-bucket key configured in the existing Actions secrets with a dedicated `no_default_allow` key and the exact bucket policy in [next actions](docs/NEXT_ACTION.md), then verify attachment and run the private-object probe. GitHub confirms the four S3 secret names exist but their metadata timestamps predate the prior 403 probe.
2. After Tigris passes, dispatch the hosted worker only through the gated recovery workflow. Then process the authorized Sintel source through the complete cloud pipeline and verify the remote object and database records.
3. GitHub Actions usage: the previous pre-run view showed `$0.10 / $12.00` included compute and `$0` billable spend; no fresh post-run meter is available. Do not authorize billable overage.
4. Owner verification of campaign eligibility, payout terms, creator/account requirements, and source rights.
5. Meta app credentials and owner-initiated account authorization.
6. Any approved notification destination, if external alerts are required.

See [next owner actions](docs/NEXT_ACTION.md).
