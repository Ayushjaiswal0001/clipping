# External blockers

Current state: 30 November 2026 (Asia/Calcutta). Repository work is limited to `Ayushjaiswal0001/clipping`; do not commit credentials.

## Remote services

- **Turso — COMPLETE for cloud authentication, migrations, transactions, and cross-run persistence.** Existing smoke runs `46287889034` and `46288197371` remain the evidence; they were not repeated.
- **Tigris — COMPLETE for private object acceptance.** Operations run `46301146048` passed endpoint/bucket validation and the adapter's private-object upload/recovery probe. Authorized Sintel source ingestion run `46300727691` also returned success after writing the source to remote storage and Turso. Earlier probe `46295939069` remains prior acceptance evidence. The bucket is private and object ACLs are disabled.
- **Single transcription job — COMPLETE.** The authorized source `775a9084-7743-43de-bace-55db9e45feb0` was queued as job `5b9f7299-3f2f-46f1-8888-6e61e67f43c6`; Operations run `46301146048` logged it as `SUCCEEDED`. Separate hosted readback run `46305179229` confirmed job status `SUCCEEDED`, attempts `1/5`, and transcript `6cb2bdda-0336-43e3-a9f1-10a789e5b730` as `COMPLETE`, language `en`, 11 segments. A second runner fetched the same row and matched SHA-256 `dc3fa57fd8fb15633657c3797313e1c9c52c21f1b398d6d16d46f3c825c93672`. Source SHA, `AUTHORIZED` status, `AUTHORIZED_URL` provenance, CC BY 3.0 evidence, and required credit were confirmed on the media record. Do not rerun the worker.

## Hosted allowance

The last observed GitHub Free meter was `$0.16 / $12.00` included Actions compute and `$0` billable usage before the CI, ingestion, worker, and transcript readback runs. Their rounded Linux runner time is estimated at about nine minutes (~`$0.054`); the implied remainder is about `$11.79`, not a refreshed account reading. The relevant hosted runs have finished. Before any further Actions dispatch, refresh the meter; never enable billing or overages.

## Remaining separate production gates

- Retry, dead-letter, and stale-lock behavior have local tests, but this successful cloud job completed on its first attempt; cloud failure recovery was not induced or verified.
- This cloud run stopped at transcription. Candidate review, rendering, and rendered-object retrieval were not run.
- Sintel's CC BY 3.0 license supports source copyright reuse with required credit and exclusions. It is not campaign-specific clearance. NASA/USGS rights remain `PENDING`.
- Meta app credentials and the owner's official consent are absent. Publishing and campaign submissions remain disabled/manual.
- Campaign/account eligibility, qualifying views, approval, payout, and ledger revenue remain `UNKNOWN`/`UNRANKED`; no campaign was joined, no content submitted or published, and no financial action occurred.

## Safety

No credential values were read, printed, or committed. No paid resource, payment method, subscription, or overage was enabled. Publishing, submissions, campaign joining, and financial actions remain disabled.
