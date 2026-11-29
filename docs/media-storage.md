# Persistent media storage

## Current implementation

The storage interface is in src/clipforge/storage.py. It includes atomic local filesystem storage and a private S3-compatible backend. The application can persist ingested sources and rendered assets by backend and object key, verify SHA-256 and byte size on upload/download, recover a missing local cache, and clean only stale partial objects under its ClipForge namespace.

Migration 006 adds storage_backend and storage_key to source and rendered-asset records. The S3 client dependency is optional; install it with:

    uv sync --locked --extra storage

Configuration is documented in .env.example. R2 mode requires an HTTPS endpoint, bucket, access key ID, secret key and region. Secrets are omitted from settings representations and must be supplied through the environment or an approved secret store.

## Zero-budget provider candidate: Cloudflare R2

R2 supports the S3 API used by this implementation. Current Cloudflare pricing lists these monthly included Standard-class allowances:

| Usage | Included |
|---|---:|
| Storage | 10 GB-month |
| Class A operations | 1 million requests |
| Class B operations | 10 million requests |
| Egress | Free |

The free tier applies to Standard storage only. Infrequent Access storage is excluded and adds retrieval fees. Above the free allowance, Standard storage is currently $0.015 per GB-month, Class A is $4.50 per million requests, and Class B is $0.36 per million requests. Cloudflare rounds usage up to billing units. See [Cloudflare R2 pricing](https://developers.cloudflare.com/r2/pricing/).

This is a zero-budget candidate only while use stays inside the free allowance. Account subscription and overage billing still apply; a free tier is not a spend cap. No account, bucket, key, or paid resource was provisioned.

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

Local storage, fake S3 upload/download, metadata integrity, corruption rejection, key traversal protection, and partial cleanup are unit-tested. The full local suite passes. There are no R2 credentials or bucket, so live endpoint connectivity, actual billable usage, and cross-workflow persistence remain unverified.
