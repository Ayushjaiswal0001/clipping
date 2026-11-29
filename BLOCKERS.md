# External blockers

Current state as of 29 November 2026. Do not commit credentials.

## GitHub Actions allowance — included compute available; cloud worker gated

GitHub access is limited to `Ayushjaiswal0001/clipping`; the fetch and push URL is `https://github.com/Ayushjaiswal0001/clipping.git`. After removing inherited token overrides, the authenticated CLI identity, private repository API, and push permission were verified as `Ayushjaiswal0001`; local and fetched remote `main` were at `8b6a49bb1c6dc27a2a030dfe8f9b3515d64ec56b` before this repair. Never use the inherited token identity. Repository Actions metadata lists the six expected Turso/Tigris secret names; values were not viewed. No repository variables are configured.

The owner billing overview showed GitHub Free included compute at `$0.04 used / $12.00 included` and Actions storage at `0 / 0.5 GB` immediately before Turso run 1. The account's `$0.00` Actions budget remains unchanged; no paid upgrade or billable overage was authorized. Run `46274905167` consumed a short hosted attempt and failed in its remote probe, so the post-run exact meter was not refreshed. The previous hosted CI `46273833772` passed in 44 seconds with 113 tests, lock check, lint and formatting; synthetic media `46268591622` passed 19 integration tests, and publishing dry run `46268698801` confirmed no Instagram API request. All eight workflows retain contents-only permissions and publishing/submission guards; automation schedules remain opt-in. Branch-protection inspection remains unavailable (HTTP 403).

## Turso

The owner reports database `clipforge-prod` and the matching repository secrets are present. `Database.connect()` passes the exact environment string as `auth_token` to `turso_serverless` 0.1.0. Inspection of that locked package shows its session builds `Authorization: Bearer <auth_token>`; ClipForge does not prepend the scheme and the SDK does not trim, quote-strip, or URL-decode the token. The hosted preflight message proves the secret contains at least one character outside `[!-~]` (visible ASCII excluding space), which includes whitespace/control or non-ASCII; GitHub masks the value, so the exact character cannot be independently identified. The earlier `Invalid header value` is consistent with a header-invalid control/newline. New local validation emits only a safe category for whitespace/non-ASCII, wrapping quotes, or an included `Bearer ` prefix. URL-encoded ASCII would remain syntactically valid but authenticate incorrectly because neither side decodes it. No token expiry/rotation evidence exists; do not regenerate it. No migration, remote auth, read/write, transaction, reconnection or persistence succeeded. After correcting the existing secret, run the smoke twice. Turso's [pricing page](https://turso.tech/pricing) lists a $0 Free plan, with overage risk dependent on provider billing configuration; no remote operation occurred here.

## Persistent media storage

The owner reports private Tigris bucket `clipforge-prod-media` and four S3 credential secrets; owner-scoped GitHub metadata confirms their names, and values were not viewed. The console confirms a Global Standard bucket on endpoint `https://t3.storage.dev` with no existing objects. The November 2026 usage view showed 0 Class A, 0 Class B, 0 GiB-month, and `$0.00`; the account page requests billing details for features beyond the free tier, and no billing details were added. Tigris' official [pricing page](https://www.tigrisdata.com/pricing/) lists 5 GB standard storage, 10,000 Class A and 100,000 Class B requests per month with free egress; the test was kept to one tiny UUID object and a few operations.

Static adapter inspection shows the initial preflight operation is boto3 `HeadObject` on a unique absent key under `clipforge/probes/`. `HeadObject` requires `s3:GetObject`; S3 semantics also return 403 rather than 404 for a missing key when the caller lacks bucket `s3:ListBucket`. Therefore run `46278129386`'s 403 may be caused by missing `ListBucket` alone if object-read permission is present, or by missing `GetObject`, a key/bucket policy mismatch, signing/configuration, or rejected credentials; the generic HEAD response cannot distinguish these. The Tigris bucket's zero-object state makes the missing-key behavior relevant. ClipForge maps the access/secret settings to boto3 access-key fields, sends to the configured endpoint, signs in region `auto`, and selects path-style addressing; the global Tigris endpoint is `https://t3.storage.dev`. Current provider screenshot from the owner shows the bucket is Private and object ACLs are disabled; the supplied usage view reports 0 operations, 0 storage and `$0.00`. No PUT/GET/DELETE occurred. Minimum adapter actions are `s3:GetObject`, `s3:PutObject`, `s3:DeleteObject` on objects below `clipforge/`, plus `s3:ListBucket` on the bucket (needed for absent-key detection and existing stale-partial listing); large boto3 media uploads may require Tigris' supported multipart actions. No admin, public, or ACL-write access is needed. Current [Tigris pricing](https://www.tigrisdata.com/pricing/) says 403 error responses are not charged and includes 5 GB Standard, 10,000 Class A and 100,000 Class B requests per month, but paid rates apply beyond allowances. The transcription worker remains gated on both DB recovery and storage preflight.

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
