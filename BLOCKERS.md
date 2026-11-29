# External blockers

Current state as of 29 November 2026. Do not commit credentials.

## GitHub Actions allowance

GitHub access is restored for the correct owner account. The repository is private, the account has push permission, and the implementation commit was pushed by fast-forward. All eight workflows are active; repo Actions secrets and variables are empty.

The Actions billing endpoint returns 404 and advertises the required OAuth scope user. The current token scopes are gist, read:org, repo, and workflow. Remaining included minutes and overage controls are therefore unknown. No hosted workflow was dispatched. The implementation push used GitHub’s documented skip-ci commit marker; no scheduled workflow body runs without CLIPFORGE_AUTOMATION_ENABLED=true. Branch-protection inspection returned HTTP 403, so protection requirements remain unverified.

## Turso

TURSO_DATABASE_URL and TURSO_AUTH_TOKEN are absent from the local environment, and the repository Actions secret list is empty. Remote connection, migration, read/write, transaction, reconnection, and cross-workflow persistence have not been exercised. Mocked driver tests and local SQLite tests pass.

## Persistent media storage

The repository now supports local storage and an S3-compatible backend suitable for Cloudflare R2. No endpoint, bucket, or access credentials are configured. Unit tests use a fake S3 client and local filesystem; no live provider upload/download or recovery test was run.

Cloudflare R2 currently includes 10 GB-month Standard storage, 1 million Class A requests, 10 million Class B requests, and free egress each month. The free tier excludes Infrequent Access storage. Usage above allowances is billable; see [current Cloudflare pricing](https://developers.cloudflare.com/r2/pricing/). No bucket or paid resource was provisioned.

## Campaign eligibility and rights

Public discovery and detail reads do not prove account-specific eligibility or campaign payout. The local database has 75 records; all remain UNKNOWN and none has a profitability score. No campaign was joined and no content was submitted.

The NASA and USGS media records remain rights PENDING for ClipForge publishing. The USGS item page labels the file Public Domain for copyright purposes, but this QA run did not establish releases, endorsement rights, or campaign-specific clearance.

## Meta authorization

No Meta App credentials or owner-authorized Instagram grant are configured. Publishing is disabled. No post was published.

## Optional alerts

No alert destination or credentials are configured.
