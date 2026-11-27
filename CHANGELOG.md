# Changelog

All notable project changes are recorded here. The current implementation is committed locally as `bc05e17` and has not yet been pushed.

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

### Verification

- 65 tests passed; Ruff lint and format checks passed; `uv lock --check` passed.
- Synthetic CPU transcription and FFmpeg processing/render validation completed.
- Remote Turso, Meta authorization/publishing, campaign eligibility, and GitHub workflow execution remain unverified.
