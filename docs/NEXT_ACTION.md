# Next owner actions

ClipForge remains **not production ready**. The local worker and its manual cloud workflow were synchronized under authenticated account `Ayushjaiswal0001`; workflow commit `8b67a5f51d2a900c1c70fc8d15c966ea5195f005` is verified on `main`. GitHub Free showed `$12.00` included compute with `$0.01` used before three short safe hosted workflows; those runs passed and Actions remains `$0` billed. The account's `$0` Actions budget remains a hard stop on billable overage; the inclusion meter had not refreshed after the runs. Turso, `CLIPFORGE_S3_*`, and Meta credentials are absent; Meta authorization and campaign-specific eligibility are unverified.

## Consolidated owner inputs to unblock cloud verification

No secret values should be sent in chat. After setting up a Turso database and private R2 Standard bucket under confirmed no-spend allowances, add these six repository Actions secrets in `Ayushjaiswal0001/clipping`:

- `TURSO_DATABASE_URL`
- `TURSO_AUTH_TOKEN`
- `CLIPFORGE_S3_ENDPOINT_URL`
- `CLIPFORGE_S3_BUCKET`
- `CLIPFORGE_S3_ACCESS_KEY_ID`
- `CLIPFORGE_S3_SECRET_ACCESS_KEY`

Then manually run `turso-smoke.yml` twice to verify the durable marker survives separate workflow executions. If that passes, place one source with confirmed campaign/promotion usage rights in the configured private bucket, enqueue it, and manually dispatch `operations-recovery.yml` with `run_transcription_worker=true`. Inspect the hosted worker logs and verify the remote transaction, object hash/size, download integrity, retry/recovery behavior, and persisted state in a separate run. The current included-compute remainder was not refreshed after prior safe jobs, so check the billing UI and keep the zero-dollar billable-overage budget unchanged first. Meta credentials/OAuth and campaign authorization are separate owner-controlled steps; publishing, joining, and submission remain disabled.

For the separate official Meta account-authorization step, create/use an owner-controlled Meta app and provide `CLIPFORGE_META_APP_ID`, `CLIPFORGE_META_APP_SECRET`, the registered `CLIPFORGE_META_REDIRECT_URI`, and `CLIPFORGE_TOKEN_ENCRYPTION_KEY` through a secure local environment or approved secret manager. Then the account owner can run `uv run --locked clipforge instagram authorize` and complete the official consent flow. Do not send values in chat. This is not required for Turso/R2 worker acceptance and does not enable publishing by itself.

1. **Keep hosted jobs bounded by the included compute allowance.** Three safe manual workflows have passed. Before any further hosted dispatch, recheck the included compute meter because it had not refreshed after those runs; keep the `$0` billable-overage budget unchanged. The remote worker remains blocked on missing secrets, not runner availability.
2. **Configure Turso only under a zero-cost account allowance.** Store `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN` as repository secrets; then run `turso-smoke.yml` to verify migrations, durable read/write, transaction, reconnect and a state marker across separate workflow executions. Scheduled automation remains disabled.
3. **Configure persistent object storage only after confirming no spend is possible.** Use a private bucket and store `CLIPFORGE_S3_ENDPOINT_URL`, `CLIPFORGE_S3_BUCKET`, `CLIPFORGE_S3_ACCESS_KEY_ID`, and `CLIPFORGE_S3_SECRET_ACCESS_KEY` as repository secrets. Then, only with a verified zero-charge runner allowance, manually dispatch `operations-recovery.yml` with `run_transcription_worker=true` to process one due transcription job. No bucket was provisioned and live operations remain unverified.
4. **Verify campaign and source rights using provider evidence.** All 73 adapter snapshot records remain `UNKNOWN`/`UNRANKED`; one public campaign page displays its rate/platform/cap/budget, but the brief and requirements are gated behind joining and owner eligibility is unknown. No campaign was joined or submitted. NASA and USGS media remain `PENDING`. Sintel source reuse is licensed under CC BY 3.0 with attribution, but campaign acceptance is unverified.
5. **Meta authorization remains owner-controlled.** No credentials or Instagram grant are configured. Publishing stays disabled; no authorization or post was initiated.
6. **For local production QA, explicitly review each candidate before rendering** with `clipforge clips review <candidate-id> --decision approve|reject --actor <reviewer> --evidence <review-notes>`. This is an internal editorial record, not publishing or campaign authorization.

No purchase, publishing, campaign join, external submission, or budget change is part of these remaining actions.
