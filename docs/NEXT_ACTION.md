# Next owner actions

ClipForge remains **not production ready**. The worker lock recovery fix is locally and host-verified; all six Turso/Tigris repository secret names are present in `Ayushjaiswal0001/clipping`. Turso smoke run [46274905167](https://github.com/Ayushjaiswal0001/clipping/actions/runs/46274905167) failed before database operations because its auth token produced an invalid HTTP header value. The owner billing page showed `$0.04 / $12.00` included compute and `0 / 0.5 GB` Actions storage before that short run; the meter was not refreshed after it. No spend, budget change, publishing, campaign join, or submission occurred.

## Consolidated owner actions

Never send secret values in chat.

1. Replace only the existing `TURSO_AUTH_TOKEN` repository secret in `Ayushjaiswal0001/clipping` using the securely saved Turso token. Store its exact single-line printable value without quotes, spaces, or line breaks. The workflow's error log masks the value, so it cannot be diagnosed further from GitHub.
2. Before object upload, confirm the Tigris account has room within its monthly free allowance. Official pricing lists 5 GB standard storage, 10,000 Class A and 100,000 Class B requests, with billable rates beyond those limits. The project probe is limited to one tiny object and removes it after verification.
3. After the Turso secret is corrected, manually run `turso-smoke.yml` twice on `main`. Each run applies migrations and verifies its durable marker using a separate connection. Do not run the worker while either smoke run fails.
4. Manually dispatch `operations-recovery.yml` with `run_storage_probe=true` and `run_transcription_worker=false`. The probe verifies upload, remote SHA-256/size, downloaded bytes, deletion, and absence using the existing S3-compatible adapter.
5. After both Turso runs and storage preflight pass, dispatch `operations-recovery.yml` with both inputs true. The worker job now depends on successful database recovery and object-storage preflight; it processes at most one due queued transcription job.
6. For real-media acceptance, queue only an already authorized source such as Sintel with its CC BY 3.0 attribution preserved. That license does not establish campaign acceptance or campaign-specific rights. Inspect transcription, editorial review, render, stored-object recovery, and analytics without publishing.

Meta setup is separate and requires owner-controlled app credentials plus an explicit Instagram consent action. Required local settings are `CLIPFORGE_META_APP_ID`, `CLIPFORGE_META_APP_SECRET`, `CLIPFORGE_META_REDIRECT_URI`, and `CLIPFORGE_TOKEN_ENCRYPTION_KEY`; never send values in chat. Campaign eligibility, gated requirements, and campaign-specific media rights remain unverified. Do not join campaigns, submit content, enable publishing, or record revenue without genuine approval and payout evidence.

The current local CLI inherits a `GITHUB_TOKEN` for a different account. For any CLI GitHub operation, remove that environment override for the process, verify `gh api user --jq .login` returns exactly `Ayushjaiswal0001`, verify the origin URL, fetch `main`, and confirm ancestry before a normal push. Do not force-push or use another GitHub account.
