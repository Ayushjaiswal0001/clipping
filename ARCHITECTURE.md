# Architecture

## Data flow

```mermaid
flowchart LR
  CR[Content Rewards public pages] --> CA[Read-only campaign adapter]
  CA --> CE[Evidence / eligibility / profit gates]
  CE --> DB[(SQLite or Turso)]
  VF[Authorized local video] --> IN[ffprobe, hash, rights record]
  IN --> DB
  IN --> ASR[faster-whisper CPU INT8]
  ASR --> SC[FFmpeg scenes, silence and heuristic candidate scores]
  SC --> DB
  SC --> R[FFmpeg vertical render, SRT, thumbnail]
  R --> QC[ffprobe validation]
  QC --> DB
  DB --> SUB[Manual urgent submission task]
  DB --> LED[Evidence-backed reward ledger]
  DB --> OPS[Quotas, jobs, reports and recovery]
  DB -. disabled gates .-> META[Meta OAuth and publishing module]
```

## Modules

- `config.py`, `db.py`, `models.py`: typed environment settings, SQLite/Turso DB-API connection, versioned migrations and job states.
- `campaigns/`: provider contract, Content Rewards public-page adapter, normalized evidence storage, eligibility evaluator, expiry monitoring and evidence-complete scoring.
- `sources.py`: local-only source ingestion, file validation, ffprobe metadata, SHA-256 deduplication, local storage, and rights state.
- `transcription.py`: FFmpeg audio extraction plus optional faster-whisper CPU INT8; timestamped words and transcript persistence.
- `intelligence.py`: scene/silence detection and explainable heuristic clip candidates. It does not claim to infer speaker identity or semantic safety.
- `rendering.py`: FFmpeg 9:16 MP4, captions, thumbnail, and output validation.
- `oauth.py`, `oauth_callback.py`, `publishing.py`: official Instagram Login endpoints, single-use state validation, an opt-in loopback-only callback server, encrypted credential storage, account checks, post state machine and guarded API client. Authorization requires the owner to open the displayed URL manually; the callback refuses GitHub Actions and publishing remains disabled by default.
- `submissions.py`, `ledger.py`: manual campaign task preparation and distinct estimate/approval/payable/paid/dispute/reject states.
- `operations.py`: quota accounting, job leases, retry/backoff, stale recovery, metrics evidence, reports and safe partial-file cleanup.
- `cli.py`: operational interface.

## Persistence

Local development uses SQLite at `.data/clipforge.db`. Remote mode uses the `turso_serverless` DB-API driver with `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN`. Migrations 001–005 are forward-only and idempotent. Remote Turso is wired but not verified because credentials are absent. Video files remain on the machine/runner filesystem; database persistence does not make media persistent.

## Automation boundaries

Actions workflows cover CI, public campaign refresh/expiry monitoring, database smoke probe, reporting, recovery, media tests, publishing dry-run, and manual submission monitoring. Read-only scheduled jobs run only when `CLIPFORGE_AUTOMATION_ENABLED=true` is set as a repository variable. No workflow publishes or submits content. GitHub cron is approximate and cannot guarantee a 30-minute submission deadline.
