# GitHub Actions workflows

## Verified remote state

The private repository is restricted to the correct owner account, `Ayushjaiswal0001`, and Actions are enabled with all eight workflows active. Worker implementation commit `96347f12ef05683f7e2eb6aaaa492c422ed455dd` and the manual worker workflow integration at `8b67a5f51d2a900c1c70fc8d15c966ea5195f005` are verified on remote `main`. Every workflow grants only `contents: read`, external actions are pinned to full commit SHAs, and every checkout sets `persist-credentials: false`.

The latest recorded successful hosted run is CI run `46038844179` for `cde7c7c`; its logs show 65 tests passed in 10.992 seconds and all steps succeeded. The newest observed run, Operations recovery `46237424369`, was skipped by its guard with no job steps. The last verified correct-owner Actions budget page showed `$0.00` budget, `$0.00` spent, 100% used, and **Usage blocked**. The billing endpoint still requires unavailable OAuth `user` scope to surface included minutes. No new workflow was dispatched and no budget setting was changed. The account Actions secret and variable lists are empty. Branch protection could not be inspected (HTTP 403).

## Workflow inventory

| Workflow | Trigger | Work | Secrets and effects |
|---|---|---|---|
| `ci.yml` | Push, pull request, manual | Locked dependencies, tests, Ruff, FFmpeg setup | `contents: read`; no production secrets |
| `campaign-discovery.yml` | Daily schedule or manual | Turso probe, public campaign refresh, expiry monitor | Requires Turso secrets; never joins, submits, or publishes |
| `analytics-report.yml` | Daily schedule or manual | Report verified stored metrics | Requires Turso secrets; no Meta Insights request |
| `operations-recovery.yml` | Every six hours or manual | Recover stale jobs and clean runner-local partial files; a separate `workflow_dispatch` worker job can execute one queued transcription when `run_transcription_worker=true` | Worker input defaults false; it requires Turso and private R2 secrets, uses only the registered transcription handler, and leaves publishing/submission disabled |
| `turso-smoke.yml` | Manual | Durable read/write probe | Requires Turso secrets; writes a probe record |
| `submission-deadlines.yml` | Manual only | List urgent submission tasks | Does not submit; no cron because cron cannot meet 30 minutes reliably |
| `media-pipeline-smoke.yml` | Manual | Synthetic ingestion, candidate, render, validation tests | No user media or production secrets |
| `publishing-dry-run.yml` | Manual | Exercise the disabled dry-run path | Does not call Meta |

Scheduled discovery, analytics, and recovery jobs have a job-level guard. They run on manual dispatch or when repository variable `CLIPFORGE_AUTOMATION_ENABLED` is `true`. No repository variables are configured, so scheduled job bodies are dormant. Publishing remains disabled and its workflow is manual-only; campaign submissions remain manual, with no automated submission workflow.

Concurrency is configured for CI by workflow/ref, with cancellation of superseded runs enabled. Campaign discovery, analytics, operations recovery, Turso smoke, and the submission deadline monitor each use a fixed workflow-specific concurrency group and do not cancel an in-progress run. The media-pipeline smoke and publishing dry-run workflows declare no concurrency group. No workflow was dispatched during this verification. The implementation commit includes GitHub's documented `[skip ci]` marker while runner allowance is unknown; GitHub documents that marker for push and pull-request events in [Skip workflow runs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/skip-workflow-runs).

The submission deadline monitor remains manual because GitHub schedules can be delayed. The transcription worker is manual-only and defaults off; no scheduled source processing or production render workflow is enabled. Its 360-minute maximum job timeout follows the [GitHub Actions workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idtimeout-minutes). The current Actions allowance remains blocked, and no hosted worker run was started.

## Remaining operational limits

The owner account currently has no repository Actions secrets. Turso workflows fail closed until `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN` are configured. Current hosted-runner usage is blocked by the zero-dollar Actions budget; no alternate account or paid allowance was used. Further hosted smoke jobs are held until the owner verifies an included zero-charge allowance and overage controls.
