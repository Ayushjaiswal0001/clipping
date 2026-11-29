# External blockers

Current state as of 29 November 2026. Do not commit credentials.

## GitHub Actions allowance — included compute available; cloud worker gated

GitHub access is limited to `Ayushjaiswal0001/clipping`; the fetch and push URL is `https://github.com/Ayushjaiswal0001/clipping.git`. After removing inherited token overrides and selecting the owner account, the authenticated CLI identity, private repository API, and push permission were verified as `Ayushjaiswal0001`. At this checkpoint, local `main` is `62166b95c3b8e4623a5d99e1cb5c339da3b0466f` and the owner-scoped Actions API lists the recent hosted runs below. Never use the inherited token identity. Repository Actions metadata lists all six expected Turso/Tigris secret names; values were not viewed. The `TURSO_AUTH_TOKEN` metadata timestamp is `2026-11-29T14:37:58Z`, before its failed run at `16:03:49Z`. No repository variables are configured.

The owner billing overview showed GitHub Free included compute at `$0.04 used / $12.00 included` and Actions storage at `0 / 0.5 GB` before the recent short hosted probes. The post-run meter has not been refreshed; no precise remaining allowance is claimed. No paid upgrade, overage, or billing change was authorized. Turso smoke `46281872126` failed its safe token-shape check before connecting. Operations recovery `46282570552` confirmed Tigris endpoint/bucket mapping, then received 403 at its initial `HeadObject`; the DB recovery job failed the same token check, and the worker was skipped. The prior CI `46280613395` passed 120 tests, lint, and format; synthetic media `46268591622` passed 19 integration tests, and publishing dry run `46268698801` confirmed no Instagram API request. All eight workflows retain contents-only permissions and publishing/submission guards; automation schedules remain opt-in. Branch-protection inspection remains unavailable (HTTP 403).

## Turso

The owner reports database `clipforge-prod` and the matching repository secrets are present. `Database.connect()` passes the exact environment string as `auth_token` to `turso_serverless` 0.1.0. The locked package builds `Authorization: Bearer <auth_token>`; ClipForge does not prepend the scheme and neither layer trims, quote-strips, or URL-decodes the token. Actual smoke run `46281872126` failed with the safe message `TURSO_AUTH_TOKEN must be visible ASCII on one line without whitespace`, before remote authentication or database operations. The secret metadata still records `2026-11-29T14:37:58Z`, before this run, so the reported owner correction is not visible in the repository secret metadata. Exact characters remain unknown and must not be exposed. Check that the existing raw token is one line, printable ASCII, with no whitespace, wrapping quotes, `Bearer ` prefix, or URL encoding. No expiry evidence exists; do not regenerate it. No remote migration, transaction, reconnection, or persistence has succeeded. After updating the existing secret, run two separate smoke executions. Turso's [pricing page](https://turso.tech/pricing) lists a $0 Free plan, with overage risk dependent on provider billing configuration.

## Persistent media storage

The owner reports private Tigris bucket `clipforge-prod-media` and four S3 credential secrets; owner-scoped GitHub metadata confirms the names, and values were not viewed. The console confirms a Global Standard bucket at `https://t3.storage.dev`; the current console view also confirms `Private` with object ACLs disabled. Operations run `46282570552` independently verified the configured endpoint, bucket name, and `auto` region without printing secret values. The November 2026 usage view showed 0 Class A, 0 Class B, 0 GiB-month, and `$0.00` before the latest preflight; no post-attempt meter refresh was captured. The account page requests billing details for features beyond the free tier, and no billing details were added. Tigris' official [pricing page](https://www.tigrisdata.com/pricing/) lists 5 GB standard storage, 10,000 Class A and 100,000 Class B requests per month with free egress.

The adapter's `put_file()` starts with boto3 `HeadObject` on a newly generated `clipforge/probes/<uuid>.bin` key; this verifies absence before upload. Run `46282570552` failed at that request with provider status/code 403, before PUT, GET, or DELETE. S3-compatible semantics permit this exact outcome for a nonexistent key when bucket `s3:ListBucket` is not granted; `HeadObject` also requires `s3:GetObject`, so the response alone cannot distinguish absent-key listing permission from object-read denial, wrong key/bucket scope, a rejected key, or signing/authentication failure. The owner reports inspecting the key policy, but its statements and bucket assignment were not independently verified: desktop access to the Access Keys view failed with `GetCursorPos` access denied, and no policy was changed. The Actions preflight verified endpoint, bucket, and region `auto`; the adapter uses SigV4 defaults and path-style addressing. The exact least-privilege actions are `s3:GetObject`, `s3:PutObject`, and `s3:DeleteObject` on `arn:aws:s3:::clipforge-prod-media/clipforge/*`, plus bucket-scoped `s3:ListBucket` on `arn:aws:s3:::clipforge-prod-media` (restricted to `clipforge/` where supported). `ListBucket` is also needed by stale-partial cleanup. The provided usage view was `$0.00`; no object mutation occurred. No admin, public, or ACL-write permission is needed. See the [AWS HeadObject permission behavior](https://docs.aws.amazon.com/boto3/latest/reference/services/s3/client/head_object.html) and [Tigris S3-compatible IAM feature description](https://www.tigrisdata.com/features/). The transcription worker remains gated on both database and storage acceptance.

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
