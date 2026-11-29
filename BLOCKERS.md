# External blockers

Current state as of 29 November 2026. Do not commit credentials.

## GitHub Actions allowance — short safe runs verified; cloud worker still gated

GitHub access is restricted to `Ayushjaiswal0001`; the remote is `https://github.com/Ayushjaiswal0001/clipping.git`. Authenticated API identity is verified separately from unauthenticated access (the latter returns 404 for the private repository). All eight workflows were inspected previously; repo Actions secrets and variables are empty.

The owner billing overview shows GitHub Free with `$12.00` included compute, `$0.01` used, and `0 / 0.5 GB` Actions storage, resetting in two days. This was observed before three short manual workflows; the account page had not refreshed its included-usage meter after those runs, so a precise post-run remainder is not claimed. The metered Actions view showed `$19.52` gross, `$19.52` included discounts and `$0` billable for 1–29 November 2026. The Actions budget remains `$0.00` with **Usage blocked**, providing a hard stop on billable overage; it was not changed. Current GitHub billing documentation explains that private-repository runners draw on included compute first and that hard budgets block further hosted usage at the limit ([Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions), [budget controls](https://docs.github.com/en/billing/how-tos/set-up-budgets)).

Three safe workflows passed on standard hosted runners under account `Ayushjaiswal0001`: CI run `46268448642` in 39 seconds (110 tests, lint and formatting), synthetic media run `46268591622` in 36 seconds (19 integration tests), and publishing dry run `46268698801` in 7 seconds. The dry-run log explicitly confirms that no Instagram API request was sent. The remote transcription worker remains default-off and secret-gated; it has not been dispatched. No budget setting was changed. Scheduled workflow bodies remain gated by `CLIPFORGE_AUTOMATION_ENABLED=true`. Branch-protection inspection returned HTTP 403, so protection requirements remain unverified. For GitHub CLI and Git operations, clear inherited `GITHUB_TOKEN`/`GH_TOKEN` overrides, verify `gh api user --jq .login` is exactly `Ayushjaiswal0001`, and confirm the exact origin URL before proceeding.

## Turso

`TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN` are absent from the local environment and the owner-scoped repository Actions secret list. No Turso CLI or authenticated Turso config was found. Remote connection, migration, read/write, transaction, reconnection, and cross-workflow persistence have not been exercised. Mocked driver tests and local SQLite tests pass. A safe local transcription worker and a default-off hosted job are available; remote persistence and hosted worker execution remain blocked by these credentials.

## Persistent media storage

The repository supports local storage and an S3-compatible backend suitable for Cloudflare R2. `CLIPFORGE_S3_ENDPOINT_URL`, `CLIPFORGE_S3_BUCKET`, `CLIPFORGE_S3_ACCESS_KEY_ID`, and `CLIPFORGE_S3_SECRET_ACCESS_KEY` are absent from the local environment and owner-scoped repository secrets. No Wrangler/AWS CLI or saved config was found. Unit tests use fake S3 and local storage; no live provider upload/download/recovery test was run.

Cloudflare R2 currently includes 10 GB-month Standard storage, 1 million Class A requests, 10 million Class B requests, and free egress each month. The free tier excludes Infrequent Access storage. Usage above allowances is billable; see [current Cloudflare pricing](https://developers.cloudflare.com/r2/pricing/). No bucket or paid resource was provisioned.

## Campaign eligibility and rights

The 29 November adapter snapshot returned 73 cards but extracted no rates or accepted-platform values, leaving all 73 records `UNKNOWN` and unscored. A supplemental read-only official page check found public payout/platform/budget facts for one campaign, but its brief and creator requirements are gated behind joining. Account-specific eligibility, source rights, and payout remain unknown; all campaigns stay `UNRANKED`. See [the dated campaign evidence](docs/campaign-review-2026-11-29.md). No campaign was joined or applied to and no content was submitted.

NASA and USGS records remain rights `PENDING`. Sintel is separately authorized for commercial copyright reuse under CC BY 3.0 when attribution and exclusions are honored. That does not establish that any campaign accepts the footage or its outputs. Three local QA clips have attribution sidecars; none was posted or submitted.

Candidate scores and `READY` labels are heuristic shortlisting signals, not editorial approval. Rendering now requires a separate persisted human editorial review decision with actor and evidence. Campaign-specific approval and commercial eligibility remain unresolved.

## Worker recovery timing

The transcription source lock lasts 24 hours while the manual hosted worker has a 360-minute job timeout. If the runner is terminated before cleanup releases the lock, recovery intentionally skips that active lock until it expires; this can defer a retry. The lock protects against concurrent duplicate transcription. Shortening it without heartbeat/termination evidence could allow overlapping work, so no lease change was made in this credential-blocked checkpoint.

Publishing and manual submission preparation both fail closed unless the campaign's stored accepted-platform evidence includes Instagram. The current public snapshot does not expose this evidence, so those gates remain closed.

## Meta authorization

`CLIPFORGE_META_APP_ID`, `CLIPFORGE_META_APP_SECRET`, `CLIPFORGE_META_REDIRECT_URI`, and `CLIPFORGE_TOKEN_ENCRYPTION_KEY` are absent from the local environment, and no owner-authorized Instagram grant is configured. Publishing is disabled. No post was published.

## Optional alerts

No alert destination or credentials are configured.
