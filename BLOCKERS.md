# External blockers

Current state as of 29 November 2026. Do not commit credentials.

## GitHub Actions allowance — last included-usage reading is stale; cloud worker gated

GitHub access is limited to `Ayushjaiswal0001/clipping`; the exact fetch/push URL is `https://github.com/Ayushjaiswal0001/clipping.git`. This checkpoint removed inherited token overrides, switched to and verified `Ayushjaiswal0001`, confirmed push permission, and fetched `main`; local and remote both matched at `fca2c7202a4639971a5fe406e0db9db264e639df`. All six expected Actions secret names exist; values were not viewed. Turso token metadata is updated at `17:01:18Z`; the four Tigris secret timestamps remain `14:38–14:39Z`, before the 403 run. No repository variables are configured.

The prior owner billing view showed `$0.10 / $12.00` included Actions compute and `$0` billable spend. It was not refreshed after Turso runs `46287889034` and `46288197371`; no current remaining quota is claimed. No upgrade, payment, or billing change occurred. Both Turso runs passed migrations and remote durable read-after-write; the second run proved persistence from the first. Tigris probe `46282570552` remains a 403 at initial `HeadObject`; the worker was skipped and no object was uploaded. All eight workflows retain contents-only permissions and publishing/submission guards; automation schedules remain opt-in.

## Turso

**Resolved and verified in cloud.** Turso secret metadata updated at `2026-11-29T17:01:18Z`; hosted smoke `46287889034` and `46288197371` both passed. Run one applied migrations 001–006 and wrote/read a durable marker across connections; run two independently read that marker without reapplying migrations. This verifies authentication, migration, transaction, and cross-run persistence. No further Turso test is needed unless a regression or credential change occurs. No credentials were regenerated.

## Persistent media storage

The owner reports private Tigris bucket `clipforge-prod-media` and four S3 credential secrets; owner-scoped GitHub metadata confirms the names, and values were not viewed. The console confirms a Global Standard bucket at `https://t3.storage.dev`; the current console view also confirms `Private` with object ACLs disabled. Operations run `46282570552` independently verified the configured endpoint, bucket name, and `auto` region without printing secret values. The November 2026 usage view showed 0 Class A, 0 Class B, 0 GiB-month, and `$0.00` before the latest preflight; no post-attempt meter refresh was captured. The account page requests billing details for features beyond the free tier, and no billing details were added. Tigris' official [pricing page](https://www.tigrisdata.com/pricing/) lists 5 GB standard storage, 10,000 Class A and 100,000 Class B requests per month with free egress.

The adapter uses HTTPS endpoint `https://t3.storage.dev`, bucket `clipforge-prod-media`, signing region `auto`, SigV4 defaults, and path-style addressing. Metadata reads and existence checks use `HeadObject` (authorized by `s3:GetObject`); writes use boto3 `upload_file` (small payload `PutObject`, large multipart transfer covered by `s3:PutObject` plus `s3:AbortMultipartUpload` for cleanup); downloads use `GetObject`; deletion uses `DeleteObject`; stale-partial cleanup uses `ListObjectsV2` (`s3:ListBucket`). The probe `46282570552` received 403 at its initial `HeadObject`, before any object mutation. The error cannot identify the cause by itself. Tigris IAM docs confirm an object-prefix resource ARN is supported, and current supported-condition documentation lists IP/time conditions but not `s3:prefix`; therefore `ListBucket` is scoped to the dedicated bucket ARN, while object operations can be scoped to `clipforge/*`. The exact policy is recorded in [next actions](docs/NEXT_ACTION.md). GitHub metadata confirms the existing four storage secret names but their timestamps predate the prior 403. No new scoped key/policy attachment is verified; no storage probe or worker was dispatched. The bucket remains private and ACLs disabled. The owner-supplied usage view was `$0.00` before the failed probe; no billing change occurred.

## Campaign eligibility and rights

The 29 November adapter snapshot returned 73 cards but extracted no rates or accepted-platform values, leaving all 73 records `UNKNOWN` and unscored. A supplemental read-only official page check found public payout/platform/budget facts for one campaign, but its brief and creator requirements are gated behind joining. Account-specific eligibility, source rights, and payout remain unknown; all campaigns stay `UNRANKED`. See [the dated campaign evidence](docs/campaign-review-2026-11-29.md). No campaign was joined or applied to and no content was submitted.

NASA and USGS records remain rights `PENDING`. Sintel is separately authorized for commercial copyright reuse under CC BY 3.0 when attribution and exclusions are honored. That does not establish that any campaign accepts the footage or its outputs. Three local QA clips have attribution sidecars; none was posted or submitted.

Candidate scores and `READY` labels are heuristic shortlisting signals, not editorial approval. Rendering now requires a separate persisted human editorial review decision with actor and evidence. Campaign-specific approval and commercial eligibility remain unresolved.

## Worker recovery timing — lease aligned; cloud behavior unverified

Direct transcription keeps its 24-hour source lock. The queued worker requests an 8-hour source-lock lease, with a two-hour margin beyond the hosted job's 360-minute hard timeout. Four focused worker tests, eight workflow safety tests, and hosted CI `46273833772` passed. The database now passes cloud smoke; the worker remains gated on the private storage probe. Cloud retries, heartbeat, lease recovery, and durable job outcomes are not verified.

Publishing and manual submission preparation both fail closed unless the campaign's stored accepted-platform evidence includes Instagram. The current public snapshot does not expose this evidence, so those gates remain closed.

## Meta authorization

`CLIPFORGE_META_APP_ID`, `CLIPFORGE_META_APP_SECRET`, `CLIPFORGE_META_REDIRECT_URI`, and `CLIPFORGE_TOKEN_ENCRYPTION_KEY` are absent from the local environment, and no owner-authorized Instagram grant is configured. Regular Meta API bearer tokens are now sent in Authorization headers, with a local regression test confirming the token is absent from normal request URLs and bodies. Meta transport tests are mocked; no real account authorization occurred. Publishing is disabled. No post was published.

## Optional alerts

No alert destination or credentials are configured.
