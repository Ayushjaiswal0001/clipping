# Next owner actions

ClipForge remains **not production ready**. Turso is verified in cloud after two independent successful hosted smoke runs. The only remaining immediate infrastructure gate is Tigris storage access; do not dispatch the transcription worker until the object-storage probe passes.

## One consolidated owner action: replace the broad Tigris key

Never send access-key values in chat. Use the Tigris console and GitHub Secrets UI directly.

The previously inspected key `clipforge-production` had Admin off, but **All buckets access: Read-write** on and no attached IAM policy. GitHub confirms the four configured storage secret names exist, but their timestamps predate the last 403 and the secret values cannot be matched to that console key. Do not use an all-bucket or administrator key for ClipForge.

1. In Tigris, create a dedicated key for this deployment. Keep Admin off. Turn off **Default allowed operations** (`no_default_allow`). Do not enable All buckets access. Attach the following custom policy to this key, scoped to the ClipForge-only private bucket:

   ```json
   {
     "Version": "2012-10-17",
     "Statement": [
       {
         "Sid": "ClipForgeObjects",
         "Effect": "Allow",
         "Action": [
           "s3:GetObject",
           "s3:PutObject",
           "s3:DeleteObject",
           "s3:AbortMultipartUpload"
         ],
         "Resource": "arn:aws:s3:::clipforge-prod-media/clipforge/*"
       },
       {
         "Sid": "ClipForgeListForProbeAndCleanup",
         "Effect": "Allow",
         "Action": "s3:ListBucket",
         "Resource": "arn:aws:s3:::clipforge-prod-media"
       }
     ]
   }
   ```

   `GetObject` authorizes `HeadObject` and downloads. `PutObject` covers normal and multipart upload parts; `AbortMultipartUpload` lets boto3 clean up a failed large upload. `ListBucket` is needed for the adapter's missing-key `HeadObject` result and `ListObjectsV2` partial cleanup. Current Tigris policy docs list IP/time conditions but not `s3:prefix`, so the list permission is bucket-wide; object reads/writes/deletes remain limited to `clipforge/*`. Do not add bucket administration, ACL, public access, or unrelated actions. See the official [Tigris IAM overview](https://www.tigrisdata.com/docs/iam/), [policy reference](https://www.tigrisdata.com/docs/iam/policies/), and [supported S3 actions](https://www.tigrisdata.com/docs/iam/policies/supported-actions/).

2. Confirm the key detail page shows default operations off and that only this bucket policy is attached. Keep `clipforge-prod-media` Private and object ACLs disabled.
3. Replace only `CLIPFORGE_S3_ACCESS_KEY_ID` and `CLIPFORGE_S3_SECRET_ACCESS_KEY` in `Ayushjaiswal0001/clipping` with the new key pair. Keep the endpoint `https://t3.storage.dev`, bucket `clipforge-prod-media`, and signing region `auto`. Never paste the new values into chat or a document.
4. Tell me when the new key is attached and those two secret updates are saved; no screenshot or credential value is needed. I can verify secret metadata changed, then run the existing bounded private storage probe with the worker input explicitly false.

## After storage passes

1. Confirm the workflow log records private upload, SHA-256/size, downloaded byte equality, delete, and absence check. The probe must leave no object behind.
2. Only then dispatch the one-job hosted transcription worker. Check remote job state, heartbeat, bounded retries/dead-letter, stale-lease recovery, and persistence across separate workflow executions.
3. Process the source-authorized Sintel media through ingestion, transcription, candidate review, rendering, and private upload/retrieval. Keep attribution. Its license does not establish campaign-specific acceptance; NASA/USGS remain `PENDING`.
4. Verify remote database records and fetched rendered-object hash. Do not join campaigns, submit content, publish, or take financial actions.

The Turso acceptance is already complete: smoke runs [`46287889034`](https://github.com/Ayushjaiswal0001/clipping/actions/runs/46287889034) and [`46288197371`](https://github.com/Ayushjaiswal0001/clipping/actions/runs/46288197371) passed on `main`, with migration and cross-run persistence evidence. Do not repeat them without a regression or a credential change.

Before further hosted runs, refresh the GitHub included-usage meter. The last observed pre-run view was `$0.10 / $12.00` included compute with `$0` billable Actions spend; post-run usage is unknown. Do not enable overages or billing. Tigris' free allowance is not a hard billing cap; do not enable billable usage.

Meta app setup and the owner's official consent remain separate owner-controlled steps. Publishing, campaign submission, campaign joining, and financial actions remain disabled.

For GitHub CLI operations, clear inherited `GITHUB_TOKEN` and `GH_TOKEN` overrides, verify `gh api user --jq .login` returns exactly `Ayushjaiswal0001`, fetch `main`, and confirm ancestry before a normal fast-forward push. Never use another account or force-push.
