# Changelog

All notable project changes are recorded here. The implementation was fast-forward pushed to private remote `main` as `59e98cef7c7c57f0c322fa9d82bf755a9e3729d4`; this entry records the related documentation follow-up.

## Unreleased — 29 November 2026

### Added

- Added atomic local and S3-compatible persistent media storage with SHA-256 and byte-size verification, recovery, namespaced partial cleanup, and migration 006 for storage metadata.
- Improved public campaign discovery label handling and prevented payout evidence from being attributed to multi-campaign containers.
- Recorded a local M3–M5 USGS QA run while retaining `PENDING` rights, and preserved the previous NASA results and rights status.
- Added current cloud blockers, production acceptance evidence, Cloudflare R2 pricing notes, and owner setup actions.

### Verification

- 96 tests passed; Ruff lint/format, `uv lock --check`, compileall, `git diff --check`, and the all-extras `pip-audit` passed.
- GitHub access was restored for the repository owner; the 10 local commits were confirmed as descendants of remote `main`, then pushed without force. Live Turso and R2 operations remain unverified.
- No new hosted workflow was dispatched because the billing allowance could not be read. Publishing remains disabled, campaign submissions remain manual, and no campaign was joined or submitted.
- The USGS sample produced 9 transcript segments, 42 word timings, 4 scene intervals, and three rendered candidates; the selected 4.33-second output passed media validation and visual spot checks, while remaining unauthorized for campaign use.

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
