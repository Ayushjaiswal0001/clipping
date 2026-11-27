# GitHub Actions workflows

All workflow files are local/uncommitted with the M2+ work and are not currently enabled on the GitHub default branch. CI uses locked dependencies, Python 3.12 and FFmpeg, then runs unit/integration tests and Ruff.

| Workflow | Trigger | Work | Secrets / effects |
|---|---|---|---|
| ci.yml | push, PR, manual | Full test suite, Ruff and formatting | contents: read; no production secrets |
| campaign-discovery.yml | daily schedule or manual | Turso probe, public campaign refresh, verified expiry monitor | Turso secrets required; never joins/submits/publishes |
| analytics-report.yml | daily schedule or manual | Report verified stored metric snapshots | Turso secrets required; no Meta Insights API |
| operations-recovery.yml | every 6h or manual | Recover stale jobs, clean runner-local partial files | Turso secrets required; no remote file cleanup |
| turso-smoke.yml | manual | Durable write/read-back probe | Turso secrets required |
| submission-deadlines.yml | manual only | List urgent tasks | No submit action; no cron because cron is not reliable within 30 minutes |
| media-pipeline-smoke.yml | manual | Synthetic ingestion/candidate/render/validation integration tests | No user media or production secrets |
| publishing-dry-run.yml | manual | Confirm disabled dry-run path | Does not call Meta |

Scheduled campaign, report and recovery jobs have a job-level guard: they run on manual dispatch, or when repository variable CLIPFORGE_AUTOMATION_ENABLED equals true. Leave the variable unset until Turso write/read-back succeeds and GitHub private-repository compute allowance/overages are understood. The repo currently has no Actions secrets.

GitHub schedules use UTC and can be delayed. Do not use them to satisfy Content Rewards' 30-minute submission deadline. There is no scheduled source processing or production render workflow because no persistent media storage or authorized source pipeline is configured.
# GitHub Actions workflow notes

- All third-party actions are pinned to full commit SHAs.
- Every workflow grants only `contents: read`; the checkout step opts out of persisting its token in Git configuration.
- Scheduled discovery, analytics, and recovery jobs require `CLIPFORGE_AUTOMATION_ENABLED=true`. No repository variable is currently configured, so their scheduled job bodies do not run.
- Publishing and submission switches are explicitly false in runtime workflows. The submission deadline monitor is manual only because cron cannot guarantee a 30-minute response.
- The private repository exposes all eight workflows and has Actions enabled. CI passed at `cde7c7c`; other workflows have not been dispatched.
- The owner account currently has no repository Actions secrets or variables. Turso workflows fail closed until its two secrets are configured.
- Additional private-runner workflows are held until remaining included Actions compute is verified; the current token does not have the OAuth `user` scope required by GitHub's billing usage API.
