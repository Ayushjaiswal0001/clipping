# External blockers

Current state as of 29 November 2026. Do not commit credentials.

## GitHub Actions allowance — short safe runs verified; cloud worker still gated

GitHub access is restricted to `Ayushjaiswal0001`; the remote is `https://github.com/Ayushjaiswal0001/clipping.git`. Authenticated API identity is verified separately from unauthenticated access (the latter returns 404 for the private repository). All eight workflows were inspected previously; repo Actions secrets and variables are empty.

The owner billing overview shows GitHub Free with `$12.00` included compute, `$0.01` used, and `0 / 0.5 GB` Actions storage, resetting in two days. This was observed before three short manual workflows; the account page had not refreshed its included-usage meter after those runs, so a precise post-run remainder is not claimed. The metered Actions view showed `$19.52` gross, `$19.52` included discounts and `$0` billable for 1–29 November 2026. The Actions budget remains `$0.00` with **Usage blocked**, providing a hard stop on billable overage; it was not changed. Current GitHub billing documentation explains that private-repository runners draw on included compute first and that hard budgets block further hosted usage at the limit ([Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions), [budget controls](https://docs.github.com/en/billing/how-tos/set-up-budgets)).

Three safe workflows passed on standard hosted runners under account `Ayushjaiswal0001`: CI run `46268448642` in 39 seconds (110 tests, lint and formatting), synthetic media run `46268591622` in 36 seconds (19 integration tests), and publishing dry run `46268698801` in 7 seconds. The dry-run log explicitly confirms that no Instagram API request was sent. The remote transcription worker remains default-off and secret-gated; it has not been dispatched. No budget setting was changed. Scheduled workflow bodies remain gated by `CLIPFORGE_AUTOMATION_ENABLED=true`. Branch-protection inspection returned HTTP 403, so protection requirements remain unverified. For GitHub CLI and Git operations, clear inherited `GITHUB_TOKEN`/`GH_TOKEN` overrides, verify `gh api user --jq .login` is exactly `Ayushjaiswal0001`, and confirm the exact origin URL before proceeding.

## Turso

`TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN` are absent from the local environment and the owner-scoped repository Actions secret list. No Turso CLI or authenticated Turso config was found. Turso's [pricing page](https://turso.tech/pricing) lists a $0 Free plan, but says excess usage is billed when overages are enabled; no account is available to verify overage settings. Remote connection, migration, read/write, transaction, reconnection, and cross-workflow persistence have not been exercised. Mocked driver tests and local SQLite tests pass. A safe local transcription worker and a default-off hosted job are available; remote persistence and hosted worker execution remain blocked by these credentials.

## Persistent media storage

The repository supports local storage and an S3-compatible backend suitable for Cloudflare R2. `CLIPFORGE_S3_ENDPOINT_URL`, `CLIPFORGE_S3_BUCKET`, `CLIPFORGE_S3_ACCESS_KEY_ID`, and `CLIPFORGE_S3_SECRET_ACCESS_KEY` are absent from the local environment and owner-scoped repository secrets. No Wrangler/AWS CLI or saved config was found. Unit tests use fake S3 and local storage; no live provider upload/download/recovery test was run.

Cloudflare R2 Standard currently includes 10 GB-month storage, 1 million Class A operations, 10 million Class B operations, and free egress; Infrequent Access has no free tier. Above-free usage is billable ([pricing](https://developers.cloudflare.com/r2/pricing/)). Cloudflare's [spending limits](https://developers.cloudflare.com/billing/manage/spend-management/) exclude R2; [budget alerts](https://developers.cloudflare.com/billing/manage/budget-alerts/) notify but do not stop charges. R2 therefore cannot be provisioned under the strict no-billable-overage requirement unless the owner verifies an adequate separate account-level bound. No bucket or paid resource was provisioned.

## Campaign eligibility and rights

The 29 November adapter snapshot returned 73 cards but extracted no rates or accepted-platform values, leaving all 73 records `UNKNOWN` and unscored. A supplemental read-only official page check found public payout/platform/budget facts for one campaign, but its brief and creator requirements are gated behind joining. Account-specific eligibility, source rights, and payout remain unknown; all campaigns stay `UNRANKED`. See [the dated campaign evidence](docs/campaign-review-2026-11-29.md). No campaign was joined or applied to and no content was submitted.

NASA and USGS records remain rights `PENDING`. Sintel is separately authorized for commercial copyright reuse under CC BY 3.0 when attribution and exclusions are honored. That does not establish that any campaign accepts the footage or its outputs. Three local QA clips have attribution sidecars; none was posted or submitted.

Candidate scores and `READY` labels are heuristic shortlisting signals, not editorial approval. Rendering now requires a separate persisted human editorial review decision with actor and evidence. Campaign-specific approval and commercial eligibility remain unresolved.

## Worker recovery timing — lease aligned; cloud behavior unverified

Direct transcription keeps its 24-hour source lock. The queued worker now requests an 8-hour source-lock lease, with a two-hour margin beyond the hosted job's 360-minute hard timeout. A terminated worker remains protected from duplicate execution until the lease expires; after that, the recovery workflow can retry it. Four focused tests verified no recovery at 7:59:59, recovery at 8:00 after simulated abrupt loss, and the unchanged 24-hour direct-call default; eight workflow safety tests passed, including a guard against reducing the margin below two hours. This fixes the excessive lease mismatch locally; the hosted timeout/lease behavior is not yet cloud-verified because credentials are absent.

Publishing and manual submission preparation both fail closed unless the campaign's stored accepted-platform evidence includes Instagram. The current public snapshot does not expose this evidence, so those gates remain closed.

## Meta authorization

`CLIPFORGE_META_APP_ID`, `CLIPFORGE_META_APP_SECRET`, `CLIPFORGE_META_REDIRECT_URI`, and `CLIPFORGE_TOKEN_ENCRYPTION_KEY` are absent from the local environment, and no owner-authorized Instagram grant is configured. Publishing is disabled. No post was published.

## Optional alerts

No alert destination or credentials are configured.
