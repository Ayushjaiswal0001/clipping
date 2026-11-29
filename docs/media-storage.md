# Persistent media storage

## Current implementation

The storage interface is in src/clipforge/storage.py. It includes atomic local filesystem storage and a private S3-compatible backend. The application can persist ingested sources and rendered assets by backend and object key, verify SHA-256 and byte size on upload/download, recover a missing local cache, and clean only stale partial objects under its ClipForge namespace.

Migration 006 adds storage_backend and storage_key to source and rendered-asset records. The S3 client dependency is optional; install it with:

    uv sync --locked --extra storage

Configuration is documented in .env.example. S3-compatible mode requires an HTTPS endpoint, bucket, access key ID, secret key and signing region. Secrets are omitted from settings representations and must be supplied through the environment or an approved secret store.

## Current provider checkpoint: Tigris

The configured provider is Tigris. Its console reports bucket `clipforge-prod-media` in Global Standard, and its global S3 endpoint is `https://t3.storage.dev`; the expected signing region is `auto`. The owner-provided settings screenshot shows the bucket is **Private** and object ACLs are disabled. The owner-provided usage view shows 0 requests, 0 storage and `$0.00`. No billing details were entered. GitHub Actions secret values are intentionally unread; the recovery workflow now checks the exact Tigris endpoint and bucket using boolean validation without printing either value.

The application uses boto3 with path-style addressing, the configured access-key ID and secret-key environment values, and the configured signing region. It does not set ACLs. The first live probe failed before upload on `HeadObject` for a unique absent object, with HTTP 403. This does not establish that the secret is wrong: `HeadObject` requires `s3:GetObject`, while S3 may report 403 for a nonexistent key when bucket `s3:ListBucket` is not allowed. Missing object permission, a key/bucket scope mismatch, or rejected signing credentials can also produce 403. Prior console inspection saw `clipforge-production` with Admin off, All buckets Read-write on, and no attached policy; the GitHub secret values were not read, so that key was not conclusively matched to the workflow credentials. No object was created.

Minimum key policy for the current adapter: `s3:GetObject`, `s3:PutObject`, `s3:DeleteObject`, and `s3:AbortMultipartUpload` on `arn:aws:s3:::clipforge-prod-media/clipforge/*`; plus `s3:ListBucket` on `arn:aws:s3:::clipforge-prod-media`. `GetObject` covers both `HeadObject` and downloads. `PutObject` covers the normal and multipart upload/part/complete operations in Tigris' supported mapping; `AbortMultipartUpload` permits failed multipart cleanup. `ListBucket` covers `ListObjectsV2` cleanup and lets the absent-key HEAD return a not-found response. Tigris' currently documented condition-key subset includes IP and time conditions but not `s3:prefix`, so list access cannot be narrowed by prefix using that documented subset; keep the bucket dedicated to ClipForge. Disable default allowed operations (`no_default_allow`) and attach this policy to a dedicated key; no Admin, all-bucket, public, bucket-administration, or ACL-write access is needed. See Tigris [policy reference](https://www.tigrisdata.com/docs/iam/policies/), [supported action mapping](https://www.tigrisdata.com/docs/iam/policies/supported-actions/), and AWS [HeadObject permission/error behavior](https://docs.aws.amazon.com/AmazonS3/latest/API/API_HeadObject.html).

Tigris lists a monthly free allowance of 5 GB Standard, 10,000 Class A and 100,000 Class B requests, with free egress. It also states that HTTP 403 error responses are not charged. Above-free usage has published rates; this is not a spend cap. See [Tigris pricing](https://www.tigrisdata.com/pricing/). No paid provisioning or billing activation occurred.

## Alternative provider: Cloudflare R2

R2 supports the S3 API used by this implementation. Current Cloudflare pricing lists these monthly included Standard-class allowances:

| Usage | Included |
|---|---:|
| Storage | 10 GB-month |
| Class A operations | 1 million requests |
| Class B operations | 10 million requests |
| Egress | Free |

The free tier applies to Standard storage only. Infrequent Access storage is excluded and adds retrieval fees. Above the free allowance, Standard storage is currently $0.015 per GB-month, Class A is $4.50 per million requests, and Class B is $0.36 per million requests. Cloudflare rounds usage up to billing units. See [Cloudflare R2 pricing](https://developers.cloudflare.com/r2/pricing/).

This is an alternative only while use stays inside the free allowance. Account subscription and overage billing still apply; a free tier is not a spend cap.

## Owner setup

1. Create a private R2 bucket using the Standard storage class.
2. Create a bucket-scoped S3 API key with only the required object permissions.
3. Set these values in the same secure environment for each workflow that reads/writes media:

       CLIPFORGE_MEDIA_STORAGE_BACKEND=r2
       CLIPFORGE_S3_ENDPOINT_URL=https://<account-id>.r2.cloudflarestorage.com
       CLIPFORGE_S3_BUCKET=<private-bucket-name>
       CLIPFORGE_S3_ACCESS_KEY_ID=<secret>
       CLIPFORGE_S3_SECRET_ACCESS_KEY=<secret>
       CLIPFORGE_S3_REGION=auto

4. Keep public access and r2.dev serving disabled. Configure spend monitoring before uploading media.
5. Run an authorized-source upload, verify the stored hash and size, remove the local cache, download it again, and compare the result. Repeat from a separate workflow execution to confirm persistence.
6. Verify render upload/recovery and stale-partial cleanup before enabling scheduled operations.

## Evidence and limits

Local storage, fake S3 upload/download, metadata integrity, corruption rejection, key traversal protection, and partial cleanup are unit-tested. The current Tigris adapter has not passed a live upload/download/delete probe; cross-workflow object persistence and real-media recovery remain unverified. The provider's exact key policy and the values of the four storage secrets were not read.
