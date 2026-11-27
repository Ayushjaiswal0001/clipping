# Changelog

All notable project changes are recorded here. The M2–M8 implementation is on private `main` at `cde7c7cb3da7e96a0669c02d24312571de00a5c7`; the latest workflow hardening below is local and not yet pushed.

## Unreleased — 27 November 2026

### Added

- M2 campaign evidence, conservative eligibility and profitability evaluation, duplicate discovery safeguards, expiry monitoring, and manual deadline tasks.
- Local authorized-source ingestion foundations with rights records, hashing, metadata, and quota accounting.
- CPU transcription, scene/silence analysis, candidate scoring, vertical rendering, subtitle generation, and output validation foundations.
- Mock-tested, disabled-by-default Meta integration interfaces; submission, ledger, reporting, recovery, and GitHub workflow foundations.
- Project instructions, evidence-based status tracking, integration documentation, and external blocker records.

### Changed

- Constrained the optional PyAV dependency to versions compatible with the tested faster-whisper release.
- Corrected the default render path and source quota accounting behavior.
- Set all eight GitHub checkouts to `persist-credentials: false` and added workflow safety regression tests.

### Verification

- 65 tests passed; Ruff lint and format checks passed; `uv lock --check` passed.
- Synthetic CPU transcription and FFmpeg processing/render validation completed.
- The remote CI workflow passed on `cde7c7c`; other hosted jobs were not dispatched. Remote Turso, Meta authorization/publishing, and campaign eligibility remain unverified.
