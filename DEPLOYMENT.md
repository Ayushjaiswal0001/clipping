# Deployment and clean-machine setup

## Local development

Requires Windows 11 or current Linux/macOS, Python 3.12, `uv`, and FFmpeg plus ffprobe.

```powershell
uv sync --locked --extra dev --extra processing --extra integrations
uv run --locked clipforge config check
uv run --locked clipforge setup
uv run --locked clipforge db migrate
uv run --locked clipforge health
uv run --locked clipforge doctor
```

The app uses local SQLite unless a complete Turso URL/token pair is exported. `.env.example` is a reference only; it is not auto-loaded. Keep `.data/` private and untracked.

## GitHub Actions persistence

The private repository is `Ayushjaiswal0001/clipping`. There is currently no Turso database and the repository's Actions secret list is empty. After creating a Turso database and token in an account you control, configure each secret using the interactive GitHub CLI prompt so values are not placed on the command line:

```powershell
gh secret set TURSO_DATABASE_URL --repo Ayushjaiswal0001/clipping
gh secret set TURSO_AUTH_TOKEN --repo Ayushjaiswal0001/clipping
gh secret list --repo Ayushjaiswal0001/clipping
gh workflow run turso-smoke.yml --repo Ayushjaiswal0001/clipping
```

The list command shows names and timestamps, not secret values. The smoke workflow runs `clipforge db probe`. Then run `campaign-discovery.yml` manually and verify a later run sees the same campaigns in Turso.

Scheduled discovery, reporting, and recovery jobs are skipped until the repository Actions variable `CLIPFORGE_AUTOMATION_ENABLED` is set to `true`. Set it only after both Turso secrets exist, the smoke succeeds, and the repository owner has checked current private-repository Actions included minutes and overage settings. GitHub cron is approximate. Publishing and submissions remain disabled regardless of this variable.

## Current cost checks

Turso's current pricing page lists a $0 Free plan with usage limits; additional usage can be billed if overages are enabled. Keep overages disabled for a zero-rupee target and recheck pricing before deployment. GitHub-hosted Actions for private repositories depend on the account plan; included compute and possible overage are account-specific. Do not assume scheduled workflows are free.

No storage bucket, Meta App, paid service, or subscription has been created by this project.
