# Next owner actions

ClipForge remains **not production ready**. The queued transcription worker's crash-recovery lease is now aligned to its hosted timeout (8h lease vs 6h maximum); four focused worker tests and eight workflow-safety tests passed. The worker and manual cloud workflow are on `Ayushjaiswal0001/clipping`; the starting commit for this checkpoint was `9778ec3`. GitHub Free showed `$12.00` included compute with `$0.01` used before three short safe hosted workflows; those runs passed and Actions remains `$0` billed. The account's `$0` Actions budget remains a hard stop on billable overage; the inclusion meter had not refreshed after the runs. Turso, `CLIPFORGE_S3_*`, and Meta credentials are absent; Meta authorization and campaign-specific eligibility are unverified.

## Consolidated owner inputs to unblock cloud verification

No secret values should be sent in chat. Set up Turso only after verifying that account overages are disabled. Cloudflare R2's free allowance is not a zero-spend guarantee: its documented spending limits exclude R2. Do not provision an R2 bucket unless the owner verifies a separate bound that prevents billable overage. If those conditions are met, add these six repository Actions secrets in `Ayushjaiswal0001/clipping`:

- `TURSO_DATABASE_URL`
- `TURSO_AUTH_TOKEN`
- `CLIPFORGE_S3_ENDPOINT_URL`
- `CLIPFORGE_S3_BUCKET`
- `CLIPFORGE_S3_ACCESS_KEY_ID`
- `CLIPFORGE_S3_SECRET_ACCESS_KEY`

Then manually run `turso-smoke.yml` twice to verify the durable marker survives separate workflow executions. If that passes, place one source with confirmed campaign/promotion usage rights in the configured private bucket, enqueue it, and manually dispatch `operations-recovery.yml` with `run_transcription_worker=true`. Inspect the hosted worker logs and verify the remote transaction, object hash/size, download integrity, retry/recovery behavior, and persisted state in a separate run. The current included-compute remainder was not refreshed after prior safe jobs, so check the billing UI and keep the zero-dollar billable-overage budget unchanged first. Meta credentials/OAuth and campaign authorization are separate owner-controlled steps; publishing, joining, and submission remain disabled.

For the separate official Meta account-authorization step, create/use an owner-controlled Meta app and provide `CLIPFORGE_META_APP_ID`, `CLIPFORGE_META_APP_SECRET`, the registered `CLIPFORGE_META_REDIRECT_URI`, and `CLIPFORGE_TOKEN_ENCRYPTION_KEY` through a secure local environment or approved secret manager. Then the account owner can run `uv run --locked clipforge instagram authorize` and complete the official consent flow. Do not send values in chat. This is not required for Turso/R2 worker acceptance and does not enable publishing by itself.

1. **Keep hosted jobs bounded by the included compute allowance.** Three safe manual workflows have passed. Before any further hosted dispatch, recheck the included compute meter because it had not refreshed after those runs; keep the `$0` billable-overage budget unchanged. The remote worker remains blocked on missing secrets, not runner availability.
2. **Configure Turso only under a verified zero-charge allowance.** Confirm overages are disabled in the owner account, store `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN` as repository secrets, then run `turso-smoke.yml` twice to verify migrations, transactions, reconnect and a persistent marker. Scheduled automation remains disabled.
3. **Configure persistent object storage only with a hard no-billable bound.** R2's free tier alone is not a spending cap. If an account-level bound is verified, use a private bucket and store the four `CLIPFORGE_S3_*` values as repository secrets. Then manually dispatch `operations-recovery.yml` with `run_transcription_worker=true` to process one due, rights-cleared job. No bucket was provisioned and live operations remain unverified.
4. **Verify campaign and source rights using provider evidence.** All 73 adapter snapshot records remain `UNKNOWN`/`UNRANKED`; one public campaign page displays its rate/platform/cap/budget, but the brief and requirements are gated behind joining and owner eligibility is unknown. No campaign was joined or submitted. NASA and USGS media remain `PENDING`. Sintel source reuse is licensed under CC BY 3.0 with attribution, but campaign acceptance is unverified.
5. **Meta authorization remains owner-controlled.** No credentials or Instagram grant are configured. Publishing stays disabled; no authorization or post was initiated.
6. **For local production QA, explicitly review each candidate before rendering** with `clipforge clips review <candidate-id> --decision approve|reject --actor <reviewer> --evidence <review-notes>`. This is an internal editorial record, not publishing or campaign authorization.

No purchase, publishing, campaign join, external submission, or budget change is part of these remaining actions.
