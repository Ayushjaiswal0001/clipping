# CLIPFORGE — Project Status & Completion Tracker

Last reviewed: 29 November 2026 (Asia/Calcutta)
Evidence: [autonomous execution log](docs/AUTONOMOUS_EXECUTION_LOG.md), [production acceptance](docs/PRODUCTION_ACCEPTANCE.md), and dated media reports.

## Decision

**Not production ready.** The local pipeline, safety controls, and persistent-storage abstraction are verified. A zero-charge hosted-runner allowance is now verified for short safe workflows. Real Turso/R2 operations, worker execution with cloud credentials, account authorization, and campaign-use rights remain unverified.

## Repository and GitHub

- Remote: https://github.com/Ayushjaiswal0001/clipping (private, default branch main).
- GitHub access is restricted to `Ayushjaiswal0001`. Both configured remote URLs are `https://github.com/Ayushjaiswal0001/clipping.git`; authenticated identity and push permission were verified as that account. The worker implementation commit `96347f12ef05683f7e2eb6aaaa492c422ed455dd` and manual cloud-worker workflow commit `8b67a5f51d2a900c1c70fc8d15c966ea5195f005` were pushed normally; a subsequent fetch and authenticated commit API both verified the workflow commit on `main`. No force-push was used.
- All eight workflows are active, actions are enabled, permissions are contents:read, and external actions are pinned to full SHAs. A fresh owner-scoped API check confirms repository Actions secrets and variables are empty. The existing operations workflow has a manual transcription-worker input that defaults false and requires Turso/R2 secrets; it has not been dispatched. Scheduled Operations recovery run `46237424369` was skipped by its guard with no job steps; the three later safe manual runs are recorded below.
- Latest owner-scoped runs on `main` at `6ef73ca7dbdaa769c273e25389f930dfa22c809a` all passed: CI `46268448642` in 39 seconds (110 tests, Ruff lint and format), synthetic media pipeline `46268591622` in 36 seconds (19 integration tests), and publishing safety dry run `46268698801` in 7 seconds. The dry-run log states no Instagram API request was sent and publishing remained disabled.
- The GitHub Free billing overview showed `$12.00` included compute with `$0.01` used and `0 / 0.5 GB` Actions storage, resetting in two days. This was observed before the three short workflow runs; the page had not refreshed its allowance meter afterward. Actions usage showed `$19.52` gross, `$19.52` included discounts and `$0` billable. The account Actions budget remains `$0.00` with **Usage blocked**, retaining a hard stop on billable overage. No budget setting was changed. Branch-protection inspection returned HTTP 403.
- The latest scheduled Operations run (`46237424369`) was skipped with zero job steps and no logs. Implementation commits use GitHub's `[skip ci]` marker; scheduled workflows remain guarded because `CLIPFORGE_AUTOMATION_ENABLED` is not configured.

## Verification completed locally

- 109 unit and integration tests passed, including the composed synthetic pipeline, idempotent transcription enqueue/worker execution, transient retry/dead-letter handling, secret-safe error recording, and recovery that respects active worker locks.
- Ruff lint and format checks, `uv lock --check`, Python compileall, and `git diff --check` passed after the latest implementation changes.
- The queued-worker lease fix passed four focused worker/recovery tests and eight workflow-safety tests, plus Ruff lint/format and diff checks. The full suite has not been rerun on the fix; CI will run on its normal push trigger after synchronization.
- Same-day acceleration checkpoint reran `uv lock --check`, Ruff lint, Ruff format, and locked all-groups/all-extras dependency audits; OSV and PyPI reported no known vulnerabilities. The test suite was not repeated because no code changed.
- Fresh `pip-audit` 2.10.1 checks against OSV and PyPI reported no known vulnerabilities for the all-extras/all-groups locked environment; no dependency changed.
- High-confidence credential-pattern scan was clean.
- Local CLI config check, doctor, database health, and publishing dry-run passed. The publishing dry-run sent no Meta request.
- Cloud credentials were checked without printing values: Turso URL/token, all `CLIPFORGE_S3_*` connection settings, and the CLI's `CLIPFORGE_META_APP_ID`, `CLIPFORGE_META_APP_SECRET`, `CLIPFORGE_META_REDIRECT_URI`, and `CLIPFORGE_TOKEN_ENCRYPTION_KEY` are absent. Turso, Wrangler, and AWS CLIs/config sessions were unavailable.

## Milestones

### M0–M1: foundation — complete locally

Typed configuration, SQLite, Turso driver integration, migrations, CLI health, redaction, disabled-by-default automation, and CI foundation are implemented. Live Turso use is still blocked by missing credentials.

### M2: campaign intelligence — partial

- Read-only Content Rewards discovery supports the current public card labels View, Show, and Preview. It safely avoids assigning reward values from shared multi-campaign containers.
- A 29 November read-only adapter refresh returned 73 public cards but extracted no payout or allowed-platform fields; all 73 snapshot records remain `UNKNOWN` and unscored. A separate official public-page check found one campaign's displayed rate, platforms, cap, and remaining budget; that does not establish hidden requirements, account eligibility, or source rights. All campaigns remain `UNRANKED`; see [the dated evidence snapshot](docs/campaign-review-2026-11-29.md).
- Current Creator Terms confirm general fee mechanics, and the public detail page exposes one campaign's advertised rate and cap. Its hidden requirements, owner eligibility, qualifying views, payout, remaining budget durability, and payout reliability remain unverified. All campaigns stay `UNRANKED`.
- No campaign was joined and no content was submitted.

### M3: source ingestion — local partial

Hashing, metadata, rights records, deduplication, quotas, and local recovery are tested. The 20.05-second USGS excerpt remains `PENDING`. A separate full Sintel source was authorized for commercial copyright reuse under Blender Foundation's CC BY 3.0 terms with attribution; its local source hash and provenance are recorded in [the 29 November media report](docs/real-media-verification-2026-11-29.md). No live cloud ingestion was possible.

### M4: AI clipping — local partial

CPU faster-whisper small INT8 produced 9 English segments and 42 word timings from the USGS excerpt. On Sintel it produced 11 English segments and 60 word timestamps; scene detection found 90 intervals and silence detection found 130 intervals totaling 193.101 seconds. Default 15–60-second candidate generation yielded none, while the 2–15-second QA window yielded five heuristic `READY` candidates. Three outputs were retained after rendering, integrity, subtitle, crop, audio and synchronization checks. The static center crop is visually mixed on this widescreen source and does not provide automatic editorial approval.

### M5: rendering — local partial

The selected USGS 4.33-second sample rendered as 1080×1920, 30 FPS H.264/AAC, 2,966,507 bytes. Its rights remain `PENDING`, and `publishing_ready=false`. Three separate Sintel outputs passed technical validation at 1080×1920/30 FPS H.264/AAC, with zero detected black frames and 13 ms audio/video duration differences. All three hashes match their database records and each has an attribution sidecar. New renders require an explicit persisted editorial review approval; heuristic `READY` is only a shortlist status. The clips have not been posted and still need campaign-specific clearance. The earlier NASA results and their `PENDING` rights status remain in [the 28 November report](docs/real-media-verification-2026-11-28.md).

### M6–M7: publishing and submissions — disabled/manual

Meta app/account authorization is absent. Publishing remains disabled. Campaign submissions remain manual; no join, post, or submission was performed.

### M8: operations — local partial

Jobs, quotas, recovery, reporting, and workflow definitions exist. The local worker idempotently queues and executes CPU transcription jobs, stores safe retry/dead-letter outcomes, and protects active work from stale recovery. Direct transcription retains its 24-hour lock; queued-worker transcription now uses an 8-hour lease, two hours beyond the hosted job's hard six-hour timeout. Four focused worker/recovery tests and eight workflow-safety tests pass, including a timeout-to-lease margin guard. The default-off cloud worker still lacks Turso/R2 credentials, so remote recovery and persistence remain unverified.

### M9: cloud synchronization and hosted smoke — partial

The local job-worker implementation was fast-forwarded to remote `main` in commit `96347f12ef05683f7e2eb6aaaa492c422ed455dd`. The existing recovery workflow's default-off, manual, secret-gated worker was committed as `8b67a5f51d2a900c1c70fc8d15c966ea5195f005` and independently verified on remote `main`. Short safe CI, synthetic-media, and publishing-dry-run workflows have now run on GitHub-hosted standard runners under the visible included compute allowance. The real transcription worker remains unrun because Turso and R2 credentials are absent.

### M10: production acceptance — blocked

Remote database transactions/recovery, real object upload/download across workflows, hosted transcription with remote services, campaign eligibility/payout evidence, campaign-specific use approval, and Meta account verification remain open. Sintel's source copyright is authorized with attribution; its clip outputs have not been cleared for any campaign.

## External blockers

1. GitHub Actions: short safe workflows pass under the verified included compute allowance. Recheck the included-usage meter before additional runs because it did not refresh after the last three jobs; the unchanged `$0` Actions budget blocks billable overage.
2. Turso database URL/token and a successful remote migration/read/write/reconnect test.
3. A private Standard R2 bucket and scoped credentials, only if the owner can verify an account-level bound against billable usage (Cloudflare's documented spend limits exclude R2), followed by live integrity and cross-workflow recovery checks.
4. Owner verification of campaign eligibility, payout terms, creator/account requirements, and source rights.
5. Meta app credentials and owner-initiated account authorization.
6. Any approved notification destination, if external alerts are required.

See [next owner actions](docs/NEXT_ACTION.md).
