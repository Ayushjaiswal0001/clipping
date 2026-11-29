# CLIPFORGE — Project Status & Completion Tracker

Last reviewed: 29 November 2026 (Asia/Calcutta)
Evidence: [autonomous execution log](docs/AUTONOMOUS_EXECUTION_LOG.md), [production acceptance](docs/PRODUCTION_ACCEPTANCE.md), and dated media reports.

## Decision

**Not production ready.** The local pipeline and safety controls remain verified. Turso smoke run `46281872126` failed local token-shape validation before connecting. The owner reports correcting the saved raw token, but the owner-scoped secret metadata still reports its last update as `2026-11-29T14:37:58Z`, before the failed run at `16:03:49Z`; no newer secret update or successful connection is evidenced. Tigris endpoint, bucket and `auto` signing-region preflight passed in run `46282570552`, but the first `HeadObject` returned 403 before any upload. The console confirms the bucket is Private with object ACLs disabled. No remote database operation or object mutation succeeded; no credentials were regenerated or billing activated.

## Repository and GitHub

- Remote: https://github.com/Ayushjaiswal0001/clipping (private, default branch main).
- GitHub access is restricted to `Ayushjaiswal0001`. Both remote URLs are `https://github.com/Ayushjaiswal0001/clipping.git`; after removing inherited token overrides, the authenticated identity was `Ayushjaiswal0001` and push permission was `true`. Repair commit `7f0e9a69ef1b13c18d837741ec352274a179deb1` is synchronized to remote `main` by fast-forward from `8b6a49bb1c6dc27a2a030dfe8f9b3515d64ec56b`. The cloud-auth evidence refresh `15695801df43bbc60729d552bdfc92da1ba8021b` was also pushed normally and matched the owner-scoped remote hash at verification. No force-push was used.
- All eight workflows are active, actions are enabled, permissions are contents:read, and external actions are pinned to full SHAs. Owner-scoped metadata confirms all six repository secret names for Turso and Tigris; secret values were not read. Repository variables remain empty. A new opt-in storage preflight in `operations-recovery.yml` uses the existing storage adapter; the transcription worker now requires both DB recovery and storage-preflight success. The worker remains undispatched.
- Latest owner-scoped hosted CI run `46280613395` passed 120 tests, Ruff lint, and formatting on `7f0e9a69ef1b13c18d837741ec352274a179deb1`; actual logs show `Ran 120 tests in 10.939s`, `All checks passed!`, and `68 files already formatted`. Turso smoke `46281872126` failed token-shape validation before DB connection. Operations run `46282570552` verified exact Tigris endpoint/bucket mapping, then failed its first `HeadObject` with HTTP 403 before upload; its DB recovery job failed the same Turso validation and the worker was skipped. No remote DB write or object upload/download/deletion was performed. Earlier synthetic media `46268591622` (19 integration tests) and publishing safety dry run `46268698801` (no Instagram request) remain passed. Current local code adds bearer-header transport for regular Meta Graph calls; the latest full local suite passes 121 tests, but all Meta calls remain mocked.
- Owner billing UI showed GitHub Free included compute `$0.04 used / $12.00 included` and Actions storage `0 / 0.5 GB` before the recent short workflows. The meter was not refreshed afterward; no precise post-run remainder is claimed. No billable overage, payment, upgrade, or budget change was performed. Tigris November meter showed 0 requests, 0 GiB-month, `$0.00` before the latest preflight; no PUT/GET/DELETE occurred, and the exact refreshed meter was not captured. Branch-protection inspection remains unavailable (HTTP 403).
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

Typed configuration, SQLite, Turso driver integration, migrations, CLI health, redaction, disabled-by-default automation, and CI foundation are implemented. Turso credentials are configured in GitHub, but the existing auth-token secret still fails safe format validation; no remote transaction has succeeded.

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

Jobs, quotas, recovery, reporting, and workflow definitions exist. The local worker idempotently queues and executes CPU transcription jobs, stores safe retry/dead-letter outcomes, and protects active work from stale recovery. Direct transcription retains its 24-hour lock; queued-worker transcription now uses an 8-hour lease, two hours beyond the hosted job's hard six-hour timeout. Four focused worker/recovery tests and eight workflow-safety tests pass, including a timeout-to-lease margin guard. The default-off cloud worker has not run: hosted database authentication and storage preflight both fail, so remote recovery and persistence remain unverified.

### M9: GitHub synchronization and CI — VERIFIED IN CLOUD

The local job-worker implementation was fast-forwarded to remote `main` in commit `96347f12ef05683f7e2eb6aaaa492c422ed455dd`. The existing recovery workflow's default-off, manual, secret-gated worker was committed as `8b67a5f51d2a900c1c70fc8d15c966ea5195f005` and independently verified on remote `main`. Short safe CI, synthetic-media, publishing-dry-run, and cloud-preflight workflows have run on GitHub-hosted standard runners. The prior cloud-checkpoint branch was `62166b95c3b8e4623a5d99e1cb5c339da3b0466f`; this session verified both local `main` and fetched `origin/main` at `117987090867f8bc851b8999cd64799e0a49a3e4`. Turso and Tigris still fail their last preflights, and the real transcription worker remains skipped.

### M10: production acceptance — BLOCKED

Remote database transactions/recovery, real object upload/download across workflows, hosted transcription with remote services, campaign eligibility/payout evidence, campaign-specific use approval, and Meta account verification remain open. Sintel's source copyright is authorized with attribution; its clip outputs have not been cleared for any campaign.

## External blockers

1. GitHub Actions: short safe workflows pass under the verified included compute allowance. Recheck the included-usage meter before additional runs because it did not refresh after the last three jobs; the unchanged `$0` Actions budget blocks billable overage.
2. Correct the existing GitHub `TURSO_AUTH_TOKEN` secret to a raw one-line token with visible ASCII and no whitespace; hosted run `46281872126` fails the safe format check before remote authentication. Then pass two separate migration/read/write smoke runs.
3. The Tigris endpoint/bucket/region preflight passes, but run `46282570552` fails `HeadObject` with 403 before upload. Verify the existing key's exact policy is attached to `clipforge-prod-media` and grants the least-privilege object and bucket actions in [next actions](docs/NEXT_ACTION.md); then pass private upload/integrity/download/delete.
4. Owner verification of campaign eligibility, payout terms, creator/account requirements, and source rights.
5. Meta app credentials and owner-initiated account authorization.
6. Any approved notification destination, if external alerts are required.

See [next owner actions](docs/NEXT_ACTION.md).
