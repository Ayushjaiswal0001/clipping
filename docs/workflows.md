# GitHub Actions workflows

## Verified remote state

The private repository has Actions enabled and all eight workflows active on remote `main` at `cde7c7cb3da7e96a0669c02d24312571de00a5c7`. Every workflow grants only `contents: read`, and all external actions are pinned to full commit SHAs. GitHub's repository setting does not require SHA pinning, so the repository relies on these pinned references.

The push-triggered CI run `46038844179` for `cde7c7c` completed successfully. No other workflow has been dispatched. Owner-account secret and variable lists are empty.

Local commit `746ab3d` sets `persist-credentials: false` on every checkout and adds workflow safety regression tests. It is verified locally but is not yet on the remote. The remote `cde7c7c` checkout steps still use the action's default credential persistence.

## Workflow inventory

| Workflow | Trigger | Work | Secrets and effects |
|---|---|---|---|
| `ci.yml` | Push, pull request, manual | Locked dependencies, tests, Ruff, FFmpeg setup | `contents: read`; no production secrets |
| `campaign-discovery.yml` | Daily schedule or manual | Turso probe, public campaign refresh, expiry monitor | Requires Turso secrets; never joins, submits, or publishes |
| `analytics-report.yml` | Daily schedule or manual | Report verified stored metrics | Requires Turso secrets; no Meta Insights request |
| `operations-recovery.yml` | Every six hours or manual | Recover stale jobs, clean runner-local partial files | Requires Turso secrets; does not delete remote media |
| `turso-smoke.yml` | Manual | Durable read/write probe | Requires Turso secrets; writes a probe record |
| `submission-deadlines.yml` | Manual only | List urgent submission tasks | Does not submit; no cron because cron cannot meet 30 minutes reliably |
| `media-pipeline-smoke.yml` | Manual | Synthetic ingestion, candidate, render, validation tests | No user media or production secrets |
| `publishing-dry-run.yml` | Manual | Exercise the disabled dry-run path | Does not call Meta |

Scheduled discovery, analytics, and recovery jobs have a job-level guard. They run on manual dispatch or when repository variable `CLIPFORGE_AUTOMATION_ENABLED` is `true`. No repository variables are configured, so scheduled job bodies are dormant. Publishing and submissions are explicitly disabled in runtime workflows.

The submission deadline monitor remains manual because GitHub schedules can be delayed. There is no scheduled source processing or production render workflow because no persistent media storage or authorized source pipeline is configured.

## Remaining operational limits

The owner account currently has no repository Actions secrets. Turso workflows fail closed until `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN` are configured. GitHub-hosted compute for private repositories uses the account's included allowance and can be billed beyond it. The billing API requires an OAuth `user` scope that the current token does not have; no additional scope was requested. Further hosted smoke jobs are held until a zero-charge allowance is verified.
