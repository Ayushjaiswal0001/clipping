# Changelog

All notable project changes are recorded here. The 29 November reliability and editorial/platform safety implementation and its acceptance records were pushed by fast-forward to the private remote; see the execution log for verified hashes. Final log checkpoint synchronization remains fast-forward only.

## Hosted single-job acceptance — 30 November 2026

- Completed one authorized Sintel source ingestion and one transcription enqueue in hosted run `46300727691`; the pinned 129,241,752-byte file matched SHA-256 `1dc6f2ca9762dfcc7d1b1843129a3e4f351d1fe935dea2241c7b359c11ebc1d8`.
- Operations run `46301146048` passed its Turso recovery and private Tigris storage probe, then logged job `5b9f7299-3f2f-46f1-8888-6e61e67f43c6` as `SUCCEEDED` in 1m52s. This was the only worker dispatch; no retry was needed.
- Updated acceptance/status records with cloud evidence and remaining limitations. No code or test suite changed in this documentation checkpoint; hosted CI `46300343306` had already passed 124 tests, lint, and format on the implementation commit.
- Read-only transcript verification now succeeded in two separate hosted jobs; the content hash matched, and source attribution was confirmed. A rendered clip run, campaign authorization, Meta consent, publication, submission, and payout remain incomplete. No billing change or paid resource was made.

## Cloud acceptance checkpoint — 29 November 2026

- Verified owner-scoped GitHub identity `Ayushjaiswal0001`; local `main` and fetched `origin/main` matched at `fca2c7202a4639971a5fe406e0db9db264e639df` before this documentation update.
- Updated Turso acceptance from blocked to verified in cloud: runs `46287889034` and `46288197371` passed migrations, remote read/write, and independent cross-run persistence. No repeat smoke run was needed.
- Inspected the S3 adapter and recovery workflow. Documented exact Tigris object and list permissions plus multipart-abort cleanup. Existing Tigris secret metadata has not changed since the prior 403; no object probe or worker dispatch was attempted.
- Recorded one owner action: create a dedicated `no_default_allow` key, attach a bucket/prefix IAM policy, and replace the two GitHub key secrets. Production remains blocked on private object acceptance, followed by worker and real-media cloud execution. No code/tests, billing, publication, campaign join/submission, or financial actions occurred.

## Unreleased — 29 November 2026

### Added

- Moved bearer-token authentication for regular Meta Graph API and publishing calls into the Authorization header; token exchange and refresh retain the documented query parameter. Added a regression test proving ordinary request URLs/bodies omit bearer tokens. Checked current official Meta publishing/OAuth docs and Tigris IAM policy syntax; no live Meta or storage request was performed.

- Added atomic local and S3-compatible persistent media storage with SHA-256 and byte-size verification, recovery, namespaced partial cleanup, and migration 006 for storage metadata.
- Improved public campaign discovery label handling and prevented payout evidence from being attributed to multi-campaign containers.
- Recorded a local M3–M5 USGS QA run while retaining `PENDING` rights, and preserved the previous NASA results and rights status.
- Serialized quota consumption and queue claims; guarded job failure and stale recovery updates; added render/transcription locks, render-cache integrity recovery, transcript reuse, and scene-result caching.
- Added a separate local Sintel M3–M5 run under the Blender Foundation's CC BY 3.0 commercial reuse terms with required attribution. NASA and USGS rights records remain unchanged.
- Recorded a fresh read-only 73-card campaign snapshot and a public-detail check of one campaign's current rates/platforms/budget; account eligibility, source rights, and true profitability remain unknown.
- Added explicit human editorial review records; rendering now fails closed until a candidate is approved with an actor and evidence. Rejected candidates cannot be approved later.
- Added a composed synthetic end-to-end test that exercises local ingest, transcription, FFmpeg scene detection/rendering, editorial review, fake object storage, a no-network publishing dry run, submission blocking without a verified post, empty analytics, and an empty revenue ledger.
- Tightened publishing and submission preparation to reject campaigns without an explicitly recorded Instagram platform allowance.
- Added current cloud blockers, production acceptance evidence, Cloudflare R2 pricing notes, and owner setup actions.
- Verified the owner-scoped GitHub Free allowance (`$12` included compute, `$0.01` used before short runs) and ran hosted CI, synthetic-media, and disabled-publishing dry-run workflows. CI passed 110 tests; the media suite passed 19 integration tests; the dry-run log confirms no Instagram API request. Actions remains `$0` billed, and the `$0` budget continues to block billable overage.
- Reconciled the workflow inventory with the verified included-runner evidence, current safe workflow run IDs, and the owner-scoped empty Actions secret/variable lists.
- Rechecked the latest owner-scoped remote and local environment: Turso/R2/Meta credentials, repository Actions secrets, and repository variables remain absent. Lock, lint, format, and locked dependency advisory audits pass; no known OSV/PyPI vulnerabilities were found. Documented the transcription lock's 24-hour crash-recovery delay relative to the six-hour worker timeout.
- Reduced the queued transcription worker's crash-recovery lock from 24 hours to an eight-hour lease while retaining the 24-hour direct-call default; verified active-lock safety and retry after simulated abrupt loss with focused tests.
- Replaced the queue's claim-only CLI with an allowlisted one-job CPU transcription worker, stable enqueue idempotency, safe bounded failure/dead-letter results, and stale recovery that respects active worker locks.
- Added a manual-only, opt-in transcription worker job to the existing recovery workflow. It defaults off, validates Turso and private R2 secrets, uses locked CPU/storage dependencies and FFmpeg, and keeps publishing and submissions disabled.
- Added a manual opt-in live S3-compatible storage probe using the existing adapter; it verifies a unique small object through upload, SHA-256/size check, download, deletion, and absence check. The transcription job now requires successful DB recovery and storage preflight.
- Added safe object-probe failure diagnostics for the operation stage and provider status/code without logging endpoint credentials or secret values.
- Added single-line printable validation for Turso auth tokens so invalid header whitespace fails without echoing secret contents.
- Made Turso token errors distinguish a stored `Bearer ` prefix and wrapping quotes from whitespace/control or non-ASCII input; confirmed the locked `turso_serverless` 0.1.0 implementation adds one `Bearer ` prefix to the raw token.
- Identified the storage preflight's first request as S3 `HeadObject` and included that operation name in redacted diagnostics. Recorded the observed 403 and its possible missing-object `ListBucket` semantics without claiming valid credentials or a successful upload.
- Added a fail-closed workflow check that compares the configured endpoint and bucket to this Tigris deployment and sets the signing region to `auto`, without printing configured values.

### Verification

- Full local suite passed 120 tests after the Turso/Tigris authentication diagnostic and endpoint-preflight changes. Ruff lint/format, `uv lock --check`, compileall, and `git diff --check` passed. No live database or object-storage operation succeeded in this checkpoint.
- GitHub Actions CI `46280613395` on commit `7f0e9a69ef1b13c18d837741ec352274a179deb1` passed 120 tests, Ruff lint, and formatting; logs showed `Ran 120 tests in 10.939s`, `All checks passed!`, and `68 files already formatted`.

- 109 tests passed, including queue execution, idempotency, bounded error handling and active-lock recovery. The FFmpeg-backed worker CLI test also passed with a deterministic transcription model. Ruff lint/format, `uv lock --check`, compileall, and `git diff --check` passed. Fresh `pip-audit` 2.10.1 checks of the locked all-extras/all-groups environment found no known vulnerabilities against OSV or PyPI; no dependency changed.
- Seven workflow safety tests passed, including default-off manual worker gating, secret names, disabled publishing/submissions, pinned actions and read-only permissions. All eight workflow YAML files parsed. The owner later added the six Turso/Tigris secret names; smoke run `46274905167` failed before DB access due to a masked invalid HTTP-header value, so the hosted worker remains undispatched. Safe CI, media smoke, and publishing dry-run workflows passed under included compute.
- The latest full local suite passed 116 tests in 62.021 seconds after the probe and token validation changes. Ruff lint/format, lock check, compileall and diff checks passed. Tigris usage was 0 requests/0 storage/$0.00 before and after its first probe. Recovery run `46277352069` failed Turso validation, its storage job failed with a sanitized error, and the transcription worker was skipped. No live Tigris operation or worker execution has passed yet.
- GitHub access is verified only for `Ayushjaiswal0001`; the worker implementation (`96347f12ef05683f7e2eb6aaaa492c422ed455dd`) and manual cloud-worker workflow (`8b67a5f51d2a900c1c70fc8d15c966ea5195f005`) were pushed by fast-forward. Fetch and authenticated API agreed on the workflow commit. Live Turso, R2 and hosted-worker operations remain unverified.
- The correct owner's Actions budget is `$0.00` with usage blocked for billable overage; three short safe hosted workflows completed under the visible GitHub Free included compute and the budget was not changed. Publishing remains disabled, campaign submissions remain manual, and no campaign was joined or submitted.
- The USGS sample produced 9 transcript segments, 42 word timings, 4 scene intervals, and three rendered candidates; the selected 4.33-second output passed media validation and visual spot checks, while remaining unauthorized for campaign use.
- Sintel produced 11 English segments, 60 word timings, 90 scenes, 130 silence intervals (193.101 seconds), and three retained verified outputs. All were 1080×1920/30 FPS H.264/AAC with 13 ms audio/video duration difference, burned-in captions, matching stored hashes, zero detected black frames, and attribution sidecars. Static center-crop quality is mixed and campaign clearance remains unknown.

## Unreleased — 27 November 2026

### Added

- M2 campaign evidence, conservative eligibility and profitability evaluation, duplicate discovery safeguards, expiry monitoring, and manual deadline tasks.
- Local authorized-source ingestion foundations with rights records, hashing, metadata, and quota accounting.
- CPU transcription, scene/silence analysis, candidate scoring, vertical rendering, subtitle generation, and output validation foundations.
- Mock-tested, disabled-by-default Meta integration interfaces; submission, ledger, reporting, recovery, and GitHub workflow foundations.
- Project instructions, evidence-based status tracking, integration documentation, and external blocker records.
- An owner-initiated, loopback-only Instagram OAuth callback server and CLI flow. It stores a credential only after verified scopes, target username, and professional account type.

### Changed

- Constrained the optional PyAV dependency to versions compatible with the tested faster-whisper release.
- Corrected the default render path and source quota accounting behavior.
- Set all eight GitHub checkouts to `persist-credentials: false` and added workflow safety regression tests.

### Verification

- 79 tests passed; Ruff lint and format checks passed; `uv lock --check` passed.
- Synthetic CPU transcription and FFmpeg processing/render validation completed.
- The remote CI workflow passed on `cde7c7c`; other hosted jobs were not dispatched. Remote Turso, Meta authorization/publishing, and campaign eligibility remain unverified.
- The local OAuth callback was exercised over loopback HTTP with mocked Meta responses. No real authorization was initiated, and publishing remains disabled.

## Unreleased — 28 November 2026

### M3–M5 verification

- Ran one documented NASA Image and Video Library sample through local ingestion, CPU transcription, scene analysis, candidate generation, and 1080×1920 rendering. Rights remain `PENDING`; the sample is not cleared for campaign or promotional reuse. Measurements and limitations are recorded in `docs/real-media-verification-2026-11-28.md`.
- Fixed clip-relative subtitle timing for nonzero seek positions, reduced subtitle size and moved captions into the lower safe area, and added a rendered-pixel regression test.
- Verified a fresh locked installation, CLI health, and all tests from a separate UV cache in an isolated local Python environment; this is partial clean-machine evidence, not a separate-host test.
- Added a production-readiness report that separates verified local evidence from unresolved account, rights, cloud, and remote-access blockers; the decision is not production-ready.

### Security

- Escaped terminal control and bidirectional-format characters from campaign names in discovery and ranking output.
- Bounded public campaign HTML by nesting depth and node count, and changed tree traversal and text extraction to iterative algorithms. Oversized structures now return an invalid-response status; oversized terms remain unknown.
- Updated `cryptography` to 50.0.2 after current OSV and PyPI advisory scans found affected versions in the previous 46.0.7 lock. The refreshed locked dependency set has no known vulnerabilities in either feed as of this review.
- Added an absolute request deadline, request-size bound, and one-request connection close to the loopback OAuth server after manual review found that a slow local client could otherwise stall its synchronous HTTP handler.
- Finalized a static security review. The two managed-scan findings and one OAuth timeout issue found in manual follow-up were fixed with regression tests. Live Meta/Turso/Content Rewards verification and GitHub branch-protection/security-alert inspection remain unavailable.

### Verification

- Full regression suite: 85 tests passed. Ruff lint/format, `uv lock --check`, locked dependency sync, workflow YAML parsing, and `git diff --check` passed.
- OSV and PyPI audits of the all-extras locked dependency set report no known vulnerabilities after the `cryptography` update.
