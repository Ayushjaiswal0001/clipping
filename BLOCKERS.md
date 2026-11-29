# External blockers

Current state as of 29 November 2026. Do not commit credentials.

## GitHub Actions allowance — included compute available; cloud worker gated

GitHub access is limited to `Ayushjaiswal0001/clipping`; the fetch and push URL is `https://github.com/Ayushjaiswal0001/clipping.git`. After removing the inherited `GITHUB_TOKEN` override from the command environment, the authenticated CLI identity, private repository API, and push permission were verified as `Ayushjaiswal0001`, and fetched `origin/main` matched local `main` at `aff65f34483b7276ea2da33d5894616aab25d70a`. Never use the inherited token identity. Repository Actions metadata lists the six expected Turso/Tigris secret names; secret values were not viewed. No repository variables are configured.

The owner billing overview showed GitHub Free included compute at `$0.04 used / $12.00 included` and Actions storage at `0 / 0.5 GB` immediately before Turso run 1. The account's `$0.00` Actions budget remains unchanged; no paid upgrade or billable overage was authorized. Run `46274905167` consumed a short hosted attempt and failed in its remote probe, so the post-run exact meter was not refreshed. The previous hosted CI `46273833772` passed in 44 seconds with 113 tests, lock check, lint and formatting; synthetic media `46268591622` passed 19 integration tests, and publishing dry run `46268698801` confirmed no Instagram API request. All eight workflows retain contents-only permissions and publishing/submission guards; automation schedules remain opt-in. Branch-protection inspection remains unavailable (HTTP 403).

## Turso

The owner reports database `clipforge-prod` and the two matching repository secret names are present. The first owner-scoped smoke run, [46274905167](https://github.com/Ayushjaiswal0001/clipping/actions/runs/46274905167), passed the secret-presence step but failed before a DB operation: `clipforge db probe` reported `ValueError: Invalid header value b'***'` (the token is masked in GitHub logs). This indicates an invalid HTTP-header value in the configured token; the value cannot be inspected from GitHub. No migration, remote read/write, transaction, reconnection or persistence was verified. Replace `TURSO_AUTH_TOKEN` securely from the saved token, without quotes, spaces or line breaks, then run the smoke twice. Turso's [pricing page](https://turso.tech/pricing) lists a $0 Free plan while usage above its allowances can be billable; provider usage and overage controls were not independently verified. Local SQLite and mocked-driver tests remain the available DB evidence.

## Persistent media storage

The owner reports private Tigris bucket `clipforge-prod-media` and four S3 credential secrets; owner-scoped GitHub metadata confirms their names, and values were not viewed. The console confirms a Global Standard bucket on endpoint `https://t3.storage.dev` with no existing objects. The November 2026 usage view showed 0 Class A, 0 Class B, 0 GiB-month, and `$0.00`; the account page requests billing details for features beyond the free tier, and no billing details were added. Tigris' official [pricing page](https://www.tigrisdata.com/pricing/) lists 5 GB standard storage, 10,000 Class A and 100,000 Class B requests per month with free egress; the test was kept to one tiny UUID object and a few operations.

Live storage job [46277352069](https://github.com/Ayushjaiswal0001/clipping/actions/runs/46277352069) verified the four secrets were present and installed the storage dependency, but the adapter probe failed with a sanitized `StorageError` before reporting which provider operation failed. A follow-up change records only the operation stage and safe provider status/code, then will rerun the same bounded probe. No upload success is claimed. The worker is gated on both DB recovery and storage preflight success.

## Campaign eligibility and rights

The 29 November adapter snapshot returned 73 cards but extracted no rates or accepted-platform values, leaving all 73 records `UNKNOWN` and unscored. A supplemental read-only official page check found public payout/platform/budget facts for one campaign, but its brief and creator requirements are gated behind joining. Account-specific eligibility, source rights, and payout remain unknown; all campaigns stay `UNRANKED`. See [the dated campaign evidence](docs/campaign-review-2026-11-29.md). No campaign was joined or applied to and no content was submitted.

NASA and USGS records remain rights `PENDING`. Sintel is separately authorized for commercial copyright reuse under CC BY 3.0 when attribution and exclusions are honored. That does not establish that any campaign accepts the footage or its outputs. Three local QA clips have attribution sidecars; none was posted or submitted.

Candidate scores and `READY` labels are heuristic shortlisting signals, not editorial approval. Rendering now requires a separate persisted human editorial review decision with actor and evidence. Campaign-specific approval and commercial eligibility remain unresolved.

## Worker recovery timing — lease aligned; cloud behavior unverified

Direct transcription keeps its 24-hour source lock. The queued worker requests an 8-hour source-lock lease, with a two-hour margin beyond the hosted job's 360-minute hard timeout. Four focused worker tests, eight workflow safety tests, and hosted CI `46273833772` passed. A regression guard now requires the worker job to depend on successful DB recovery and the manual object-storage preflight. Hosted worker recovery remains unverified because the Turso secret currently fails HTTP-header validation and the storage probe has not yet run.

Publishing and manual submission preparation both fail closed unless the campaign's stored accepted-platform evidence includes Instagram. The current public snapshot does not expose this evidence, so those gates remain closed.

## Meta authorization

`CLIPFORGE_META_APP_ID`, `CLIPFORGE_META_APP_SECRET`, `CLIPFORGE_META_REDIRECT_URI`, and `CLIPFORGE_TOKEN_ENCRYPTION_KEY` are absent from the local environment, and no owner-authorized Instagram grant is configured. Publishing is disabled. No post was published.

## Optional alerts

No alert destination or credentials are configured.
