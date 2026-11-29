# External blockers

Current state as of 29 November 2026. Do not commit credentials.

## GitHub Actions allowance

GitHub access is restricted to `Ayushjaiswal0001`; the remote is `https://github.com/Ayushjaiswal0001/clipping.git`. Authenticated API identity is verified separately from unauthenticated access (the latter returns 404 for the private repository). All eight workflows were inspected previously; repo Actions secrets and variables are empty.

The account-scoped usage page groups Actions separately and shows `$19.52` gross, `$0` billed for 1–29 November 2026. The Actions budget is `$0.00` of `$0.00`, 100% used, and **Usage blocked**. This does not expose an included-minute balance; the authenticated billing API requires the unavailable OAuth `user` scope. The latest scheduled Operations recovery run (`46237424369`) was skipped with zero job steps and no logs. The manual transcription worker remains default-off and secret-gated; it has not been dispatched. No budget setting was changed. Commits use GitHub's documented skip-ci marker while usage is blocked; scheduled workflow bodies remain gated by `CLIPFORGE_AUTOMATION_ENABLED=true`. Branch-protection inspection returned HTTP 403, so protection requirements remain unverified. For GitHub CLI and Git operations, clear inherited `GITHUB_TOKEN`/`GH_TOKEN` overrides, verify `gh api user --jq .login` is exactly `Ayushjaiswal0001`, and confirm the exact origin URL before proceeding.

## Turso

TURSO_DATABASE_URL and TURSO_AUTH_TOKEN are absent from the local environment, and the repository Actions secret list is empty. Remote connection, migration, read/write, transaction, reconnection, and cross-workflow persistence have not been exercised. Mocked driver tests and local SQLite tests pass. A safe local transcription worker is now available, but its remote persistence and hosted execution remain blocked by these missing credentials and runner allowance.

## Persistent media storage

The repository now supports local storage and an S3-compatible backend suitable for Cloudflare R2. The expected `CLIPFORGE_S3_*` settings are absent, and no endpoint, bucket, or access credentials are configured. Unit tests use a fake S3 client and local filesystem; no live provider upload/download or recovery test was run.

Cloudflare R2 currently includes 10 GB-month Standard storage, 1 million Class A requests, 10 million Class B requests, and free egress each month. The free tier excludes Infrequent Access storage. Usage above allowances is billable; see [current Cloudflare pricing](https://developers.cloudflare.com/r2/pricing/). No bucket or paid resource was provisioned.

## Campaign eligibility and rights

The 29 November public listing recheck returned 73 cards, no visible campaign rates or accepted-platform values, 73 `UNKNOWN` eligibility results, zero scores, and no observed campaign reward facts in the isolated snapshot. Account-specific eligibility and campaign-specific earnings remain unknown. See [the dated campaign evidence](docs/campaign-review-2026-11-29.md). No campaign was joined or applied to and no content was submitted.

NASA and USGS records remain rights `PENDING`. Sintel is separately authorized for commercial copyright reuse under CC BY 3.0 when attribution and exclusions are honored. That does not establish that any campaign accepts the footage or its outputs. Three local QA clips have attribution sidecars; none was posted or submitted.

Candidate scores and `READY` labels are heuristic shortlisting signals, not editorial approval. Rendering now requires a separate persisted human editorial review decision with actor and evidence. Campaign-specific approval and commercial eligibility remain unresolved.

Publishing and manual submission preparation both fail closed unless the campaign's stored accepted-platform evidence includes Instagram. The current public snapshot does not expose this evidence, so those gates remain closed.

## Meta authorization

No Meta App credentials or owner-authorized Instagram grant are configured. Publishing is disabled. No post was published.

## Optional alerts

No alert destination or credentials are configured.
