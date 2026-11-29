# ClipForge Engine

ClipForge is a rights-aware workflow for public campaign discovery, local video processing, vertical rendering, and guarded Instagram integration.

## Verified state (29 November 2026)

The private repository is accessible as `Ayushjaiswal0001`. Implementation commit `59e98cef7c7c57f0c322fa9d82bf755a9e3729d4` is on remote `main`; this status page records the documentation follow-up. All eight workflows are active, but no new hosted run was started because remaining Actions minutes and overage controls could not be verified. No repository Actions secrets or variables are configured. The local pipeline and safety checks pass; Turso and live object storage remain unverified, so ClipForge is not production ready. See [the project tracker](PROJECT_STATUS.md), [acceptance record](docs/PRODUCTION_ACCEPTANCE.md), and [execution log](docs/AUTONOMOUS_EXECUTION_LOG.md) for evidence and limitations.

| Area | What works locally | What is still external or disabled |
|---|---|---|
| M2 campaigns | Read-only Content Rewards discovery and detail reads; normalized evidence; fail-closed eligibility and scoring; expiry checks; urgent manual-submission task tracking | 75 stored campaigns remain `UNKNOWN` and unranked pending account-specific eligibility and payout evidence; no campaign is joined |
| M3 sources | Local validation, ffprobe metadata, SHA-256 deduplication, explicit rights state, local and S3-compatible persistent storage abstraction | No cloud bucket or credentials; no live object-storage verification |
| M4 processing | Optional faster-whisper CPU INT8 transcription, timestamped words, FFmpeg scene/silence analysis, explainable heuristic candidates | Speaker diarization, semantic/topic model, and automated safety review are not implemented |
| M5 rendering | FFmpeg vertical MP4 render, captions, thumbnail, ffprobe validation; synthetic and one short USGS QA sample | Centered crop only; USGS sample rights remain `PENDING`; remote assets unverified |
| M6 Instagram | Current Instagram Login OAuth primitives, loopback-only opt-in callback, encrypted token persistence, mocked publishing flow, kill switch and account/approval gates | No Meta app credentials or real account authorization; live API requests and publishing remain unverified and disabled |
| M7 submissions/revenue | Manual submission preparation and monitoring; evidence-backed reward ledger | No Content Rewards submission API or automatic submission; withdrawals stay manual |
| M8 operations | Quotas, job retries/recovery, locks, metrics snapshots, usage/report CLI, Actions workflows | No Turso credentials or object bucket; external alerts and production schedules remain disabled |

No campaign has been joined, no post submitted, no Instagram post published, and no paid AI API is used.

The 28 November 2026 security review and its verified limitations are recorded in [the security review](docs/security-review-2026-11-28.md).

## Instagram authorization (owner-initiated only)

The optional `instagram authorize` command starts a bounded callback listener on `127.0.0.1` and prints the official Instagram authorization URL for the account owner to open manually. Configure `CLIPFORGE_META_APP_ID`, `CLIPFORGE_META_APP_SECRET`, `CLIPFORGE_META_REDIRECT_URI` (registered exactly in the Meta app), and `CLIPFORGE_TOKEN_ENCRYPTION_KEY` in the process environment or an approved secret manager. The default callback is `http://127.0.0.1:8765/instagram/callback`; the Meta app must permit that exact redirect URI. Install the `integrations` extra for token encryption.

The callback verifies single-use OAuth state, granted scopes, the configured target username, and professional account type before storing the encrypted credential. It cannot publish or submit content. Do not run the command until the account owner is ready to complete official Meta consent; real publishing remains disabled.

## Setup

Requirements: Python 3.12, `uv`, and FFmpeg/ffprobe on `PATH`.

```powershell
uv sync --locked --extra dev --extra processing --extra integrations
uv run --locked clipforge setup
uv run --locked clipforge doctor
uv run --locked clipforge health
uv run --locked clipforge config check
```

By default the SQLite database is `.data/clipforge.db`. `.env.example` documents supported environment names, but the application does not automatically load a `.env` file. Set values in the process environment or your approved secret manager.

For persistent remote access, set both `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN`; the application rejects a partial pair. GitHub Actions workflows require repository secrets with those exact names. Neither secret is configured for this repository, so only local SQLite has been verified. See [database operations](docs/database.md) and [persistent media storage](docs/media-storage.md).

## Campaign discovery

```powershell
uv run --locked clipforge campaigns refresh
uv run --locked clipforge campaigns rank
uv run --locked clipforge campaigns monitor
```

Discovery reads public Content Rewards pages and terms only. It does not call `/api/`, join campaigns, download campaign assets, submit posts, or publish. Details unavailable to the static public-page adapter remain unknown. See [the M2 notes](docs/m2-campaign-discovery.md) and the [27 November campaign review](docs/campaign-review-2026-11-27.md).

## Local source and media workflow

Only use a local video you own or are authorized to process. Ingestion defaults to rights `PENDING`; the evidence flags are an explicit operator attestation, not an automated rights check.

```powershell
uv run --locked clipforge sources add .\media\authorized-video.mp4 --rights-confirmed --evidence "Describe the license or authorization"
uv run --locked clipforge sources inspect <source-id>
uv run --locked clipforge process <source-id> --model small
uv run --locked clipforge scenes detect <source-id>
uv run --locked clipforge clips generate <source-id> --minimum-seconds 8 --maximum-seconds 60
uv run --locked clipforge clips list --source-id <source-id>
uv run --locked clipforge render <candidate-id>
uv run --locked clipforge validate <rendered-file.mp4>
```

The first `small` model run downloads open-source weights from Hugging Face; inference runs locally on CPU with INT8. The media pipeline has been exercised on locally generated synthetic speech/video and a short USGS Public Domain-labeled excerpt for private QA. That excerpt remains `PENDING` for releases and campaign use; see [the 29 November media report](docs/real-media-verification-2026-11-29.md). NASA results and rights status are preserved in [the 28 November report](docs/real-media-verification-2026-11-28.md).

## Safe checks

```powershell
uv lock --check
uv sync --locked --extra dev --extra processing --extra integrations
uv run --locked python -m unittest discover -s tests -v
uv run --locked ruff check .
uv run --locked ruff format --check .
```

`tests.test_pipeline` performs local FFmpeg integration tests. The separate CPU smoke run used locally generated Windows TTS and the cached `Systran/faster-whisper-small` model; no external media was used.

## Safety defaults

All automation switches default to `false`. Instagram publishing also requires a database kill switch to be disabled, an authorized matching account, valid encrypted credential, eligible campaign, rights evidence, approved render, and approval record. CLI `publish --execute` is currently guarded and does not send a real request. Campaign submission is manual-only.

See [Architecture](ARCHITECTURE.md), [Security](SECURITY.md), [Deployment](DEPLOYMENT.md), [Operations](OPERATIONS.md), and [Blockers](BLOCKERS.md).
