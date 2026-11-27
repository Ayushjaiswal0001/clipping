# Operations

## Safety

Publishing and submissions are disabled. Scheduled read-only Actions jobs are skipped until the repository variable CLIPFORGE_AUTOMATION_ENABLED=true is configured. Leave it unset until Turso works and the account's included private Actions usage and overages are checked.

## Local operator routine

```powershell
uv run --locked clipforge doctor
uv run --locked clipforge health
uv run --locked clipforge campaigns refresh
uv run --locked clipforge campaigns rank
uv run --locked clipforge campaigns monitor
uv run --locked clipforge report
uv run --locked clipforge usage
uv run --locked clipforge jobs list
```

Read campaign evidence and missing fields with campaigns inspect followed by the internal campaign ID. Treat docs/campaign-review-2026-11-27.md as a historical page snapshot only; refresh before decision-making.

## Manual 30-minute submission path

Content Rewards' current Creator Terms require a published post URL to be submitted within 30 minutes. The help page requires a public post from an account connected and verified in Content Rewards and blocks a post already submitted elsewhere. GitHub cron cannot provide a reliable trigger inside this window.

The designed urgent path is:

1. After an authorized post is published, confirm the post is public and capture its canonical URL and publication timestamp immediately.
2. Match the post to one campaign and check campaign status, account linkage, source rights, and requirements.
3. Prepare the local task with submissions prepare --campaign-id <internal-campaign-id> --post-id <verified-post-id>.
4. Use submissions monitor and submissions inspect <task-id> to show remaining time and status.
5. The operator opens Content Rewards, checks its review/acceptance box, and submits the public URL manually.
6. Record the resulting provider response/evidence in the ClipForge ledger after manual confirmation.

No automatic Content Rewards submit adapter exists. No M2 workflow may join, submit, or publish. This path requires an already verified post record; live Instagram publishing is not connected and no manual post import flow is currently exposed by the CLI.

## Workflow cadence

All GitHub cron expressions are UTC and approximate:

- Campaign discovery and verified-deadline expiry monitor: daily at 06:23 UTC.
- Analytics snapshot report: daily at 07:41 UTC.
- Stale-job recovery and runner-local partial cleanup: every six hours at minute 17.
- Turso probe, synthetic media suite, publishing dry run: manual dispatch.
- Submission deadline monitor: manual dispatch only because cron delays cannot meet the 30-minute requirement.

The scheduled jobs require Turso secrets and the repository variable guard. The runner filesystem is ephemeral: recovery can update durable jobs in Turso, but runner-local cleanup cannot clean files from earlier runs. It is not a remote media cleanup service.

## Recovery

jobs recover releases stale leases and schedules eligible retries using bounded attempts and backoff. Terminal jobs are not requeued. Failed jobs past the attempt limit stay in the dead-letter state for review. cleanup --root <storage-root> --older-than-days 7 only deletes old regular *.partial files under the explicit root; it does not delete complete media.
