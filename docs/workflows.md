# GitHub Actions workflows

## Verified remote state

The private repository is accessible under the correct owner account, `Ayushjaiswal0001`, and Actions are enabled with all eight workflows active. Implementation commit `59e98cef7c7c57f0c322fa9d82bf755a9e3729d4` is on remote `main`; this documentation set records its follow-up. Every workflow grants only `contents: read`, external actions are pinned to full commit SHAs, and every checkout sets `persist-credentials: false`.

The latest recorded successful hosted run is CI run `46038844179` for `cde7c7c`; its logs show 65 tests passed in 10.992 seconds and all steps succeeded. Six other runs in the inspected history were skipped by guards. No new hosted execution was started because the remaining private-repository Actions minutes and overage settings could not be verified. The owner billing endpoint returned 404 and indicated that the current token lacks the `user` OAuth scope. The account Actions secret and variable lists are both empty. Branch protection could not be inspected (HTTP 403).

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

Scheduled discovery, analytics, and recovery jobs have a job-level guard. They run on manual dispatch or when repository variable `CLIPFORGE_AUTOMATION_ENABLED` is `true`. No repository variables are configured, so scheduled job bodies are dormant. Publishing remains disabled and its workflow is manual-only; campaign submissions remain manual, with no automated submission workflow.

Concurrency is configured for CI by workflow/ref, with cancellation of superseded runs enabled. Campaign discovery, analytics, operations recovery, Turso smoke, and the submission deadline monitor each use a fixed workflow-specific concurrency group and do not cancel an in-progress run. The media-pipeline smoke and publishing dry-run workflows declare no concurrency group. No workflow was dispatched during this verification. The implementation commit includes GitHub's documented `[skip ci]` marker while runner allowance is unknown; GitHub documents that marker for push and pull-request events in [Skip workflow runs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/skip-workflow-runs).

The submission deadline monitor remains manual because GitHub schedules can be delayed. There is no scheduled source processing or production render workflow because no persistent media storage or authorized source pipeline is configured.

## Remaining operational limits

The owner account currently has no repository Actions secrets. Turso workflows fail closed until `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN` are configured. GitHub-hosted compute for private repositories uses the account's included allowance and can be billed beyond it. The billing API requires an OAuth `user` scope that the current token does not have; no additional scope was requested. Further hosted smoke jobs are held until a zero-charge allowance is verified.
