# Production acceptance

Last reviewed: 30 November 2026 (Asia/Calcutta). Evidence is labeled local or cloud below.

**Decision: NOT PRODUCTION READY.** One authorized real-media source completed a hosted transcription job. Full candidate review/render/retrieval, cloud recovery testing, campaign clearance, Meta authorization, and revenue verification remain open.

## Current single-job cloud acceptance

| Area | Status | Evidence | Limit |
|---|---|---|---|
| GitHub repository access | VERIFIED IN CLOUD | Repository `Ayushjaiswal0001/clipping`; correct identity `Ayushjaiswal0001`; `main` at `644ce647773aa81d3c13326c233880b34bac13c0` for runs below. Documentation changes were pushed by fast-forward and the final remote hash was verified. | Never use another account or force-push. |
| CI | VERIFIED IN CLOUD | [`46300343306`](https://github.com/Ayushjaiswal0001/clipping/actions/runs/46300343306) passed 124 tests, lint, and formatting on `644ce64`. | Tests were not repeated for this documentation-only update. |
| Turso | VERIFIED IN CLOUD | Earlier independent smoke runs [`46287889034`](https://github.com/Ayushjaiswal0001/clipping/actions/runs/46287889034) and [`46288197371`](https://github.com/Ayushjaiswal0001/clipping/actions/runs/46288197371) passed remote authentication, migrations 001–006, read/write transaction, and cross-run marker persistence. The later source enqueue and worker runs successfully wrote the remote source/job and executed the transcript commit path. | No post-worker SQL readback of the transcript row was available in this session. Do not repeat smoke runs absent a regression. |
| Tigris private storage | VERIFIED IN CLOUD | Prior object acceptance [`46295939069`](https://github.com/Ayushjaiswal0001/clipping/actions/runs/46295939069) passed private upload, integrity, download, deletion, and absence. In [`46301146048`](https://github.com/Ayushjaiswal0001/clipping/actions/runs/46301146048), endpoint/bucket checks and a fresh storage probe passed. The source ingestion run [`46300727691`](https://github.com/Ayushjaiswal0001/clipping/actions/runs/46300727691) also uploaded the authorized source to the private bucket. | Owner's latest Tigris usage screen predates these operations; no new paid resource was provisioned. |
| Authorized source and queue | VERIFIED IN CLOUD | Run [`46300727691`](https://github.com/Ayushjaiswal0001/clipping/actions/runs/46300727691) verified Sintel size `129,241,752` bytes and SHA-256 `1dc6f2ca9762dfcc7d1b1843129a3e4f351d1fe935dea2241c7b359c11ebc1d8`; source `775a9084-7743-43de-bace-55db9e45feb0` was recorded as `AUTHORIZED` / `AUTHORIZED_URL`; exactly one idempotent transcription job `5b9f7299-3f2f-46f1-8888-6e61e67f43c6` was queued `0/5`. | Blender Foundation CC BY 3.0 requires credit `© copyright Blender Foundation | durian.blender.org` and the recorded exclusions. This is not campaign-specific clearance. |
| Hosted transcription | VERIFIED IN CLOUD | Operations run [`46301146048`](https://github.com/Ayushjaiswal0001/clipping/actions/runs/46301146048) passed database recovery/migrations and storage probe, then logged `Job 5b9f7299-3f2f-46f1-8888-6e61e67f43c6: SUCCEEDED`. Worker duration was 1m52s. The transcription function commits a transcript row before returning; its status is `COMPLETE` when segments exist and `PARTIAL` otherwise. The job success transition was committed afterward. | First attempt succeeded. No retry, dead-letter, or induced stale-lease recovery occurred. No independent post-run SQL readback, transcript status, text, or segment count was recorded. Do not rerun this worker. |
| Safety | VERIFIED IN CLOUD | Both recovery and worker workflows kept publishing, submission, and production flags false; the workflow dispatched only the worker and private storage probe. | No publishing, campaign join/submission, or financial action is authorized. |
| Included Actions allowance | ESTIMATED, NOT LIVE | Last observed owner meter was `$0.16 / $12.00` included compute and `$0` billable spend before CI, ingestion, and Operations runs. Their rounded Linux time is estimated at ~7 min (~`$0.042`), implying roughly `$11.80` remains. | Current meter was not refreshed. Refresh it before any further hosted compute; never enable paid overages. |

## Required task register

Each task has exactly one status: `COMPLETE`, `BLOCKED`, or `NOT STARTED`.

| # | Task | Status | Evidence / remaining condition |
|---:|---|---|---|
| 1 | Fix worker recovery timing | COMPLETE | Queued worker uses an 8-hour lock lease, two hours beyond the workflow's 6-hour hard timeout; local recovery tests and CI pass. This avoids lease expiry during the bounded run. The implementation uses a fixed lease, not periodic heartbeat renewal. |
| 2 | Configure Turso | COMPLETE | Authenticated remote migrations and transaction verified; separate smoke runs proved persistence. |
| 3 | Configure Tigris | COMPLETE | Private object probe passed upload/integrity/download/delete/absence; source upload also succeeded. Endpoint `https://t3.storage.dev`, bucket `clipforge-prod-media`, region `auto`. |
| 4 | Verify cloud infrastructure | COMPLETE | Turso and Tigris both passed their remote acceptance paths; source and job rows were written remotely. |
| 5 | Run hosted worker | COMPLETE | Exactly one authorized job was dispatched and completed `SUCCEEDED`; no retry was needed. Independent transcript readback is not available from this session. |
| 6 | Real-media M3–M5 cloud acceptance | BLOCKED | Ingestion and transcription completed for the authorized Sintel source. Candidate editorial review, cloud rendering, and rendered-object retrieval were not part of the single-job run. |
| 7 | Meta OAuth/account authorization | BLOCKED | App credentials and owner consent are absent; no OAuth grant was completed. |
| 8 | Campaign eligibility and payout terms | BLOCKED | Account eligibility, gated campaign terms, accepted-platform evidence, and actual payout remain unverified; states stay `UNKNOWN`/`UNRANKED`. |
| 9 | Campaign-specific media rights | BLOCKED | Sintel's CC BY 3.0 permits attributed copyright reuse but does not establish campaign acceptance. NASA/USGS remain `PENDING`. |
| 10 | Publishing dry-run readiness | COMPLETE | Existing hosted safety dry-run [`46268698801`](https://github.com/Ayushjaiswal0001/clipping/actions/runs/46268698801) passed without a Meta API request. Actual publishing stays disabled. |
| 11 | Analytics/revenue verification | NOT STARTED | No campaign was joined, no content submitted, and there is no genuine approval or payout evidence. Ledger revenue is unverified. |
| 12 | Final production release | BLOCKED | Full M3–M5 cloud pipeline, campaign/Meta owner gates, and the release acceptance criteria above are incomplete. |

## Rights, cost, and safety record

Sintel source use is authorized under Blender Foundation's [CC BY 3.0 sharing terms](https://durian.blender.org/sharing/) and its [official download page](https://durian.blender.org/download/), with attribution/exclusions recorded in the source. No assumption is made about campaign-specific rights. No secrets were read or committed. No payment method, subscription, paid resource, or overage was enabled. No campaign was joined, no content was submitted or published, and no financial action occurred.

The full chronology and exact evidence links are in [the autonomous execution log](AUTONOMOUS_EXECUTION_LOG.md). Prior local Sintel/NASA/USGS and M3–M5 results remain in the dated media reports.
