# Changelog

All notable project changes are recorded here. M2–M8 foundations are on private remote `main` at `cde7c7cb3da7e96a0669c02d24312571de00a5c7`; local workflow hardening and OAuth callback work remain ahead of that remote while private Actions allowance is unverified.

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
