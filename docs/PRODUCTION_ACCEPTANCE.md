# Production acceptance

Last reviewed: 30 November 2026 (Asia/Calcutta). Evidence is labeled local or cloud below.

**Decision: NOT PRODUCTION READY.** One authorized real-media source completed hosted transcription, and its persisted transcript was independently fetched twice from Turso. Full candidate review/render/retrieval, cloud recovery testing, campaign clearance, Meta authorization, and revenue verification remain open.

## Current single-job cloud acceptance

| Area | Status | Evidence | Limit |
|---|---|---|---|
| GitHub repository access | VERIFIED IN CLOUD | Repository `Ayushjaiswal0001/clipping`; workflow dispatches and documentation pushes used `Ayushjaiswal0001`; ancestry-safe pushes completed. | Never use another account or force-push. |
| CI | VERIFIED IN CLOUD | [`46300343306`](https://github.com/Ayushjaiswal0001/clipping/actions/runs/46300343306) passed 124 tests, lint, and formatting on `644ce64`. Targeted workflow-safety checks (10 tests), Ruff, format, and diff checks passed for the verifier. | Full suite was not repeated for the readback/docs change. |
| Turso | VERIFIED IN CLOUD | Earlier independent smoke runs [`46287889034`](https://github.com/Ayushjaiswal0001/clipping/actions/runs/46287889034) and [`46288197371`](https://github.com/Ayushjaiswal0001/clipping/actions/runs/46288197371) passed authentication, migrations 001–006, read/write transaction, and cross-run marker persistence. Readback run [`46305179229`](https://github.com/Ayushjaiswal0001/clipping/actions/runs/46305179229) queried the exact job/source/transcript from two separate hosted runners and matched the content hash. | No smoke rerun was needed. |
| Tigris private storage | VERIFIED IN CLOUD | Prior object acceptance [`46295939069`](https://github.com/Ayushjaiswal0001/clipping/actions/runs/46295939069) passed private upload, integrity, download, deletion, and absence. Operations run [`46301146048`](https://github.com/Ayushjaiswal0001/clipping/actions/runs/46301146048) also passed endpoint/bucket checks and the storage probe. Source ingestion [`46300727691`](https://github.com/Ayushjaiswal0001/clipping/actions/runs/46300727691) uploaded Sintel to the private bucket. | Latest owner usage screenshot predates these operations. |
| Authorized source and queue | VERIFIED IN CLOUD | Run `46300727691` verified Sintel size `129,241,752` bytes and SHA-256 `1dc6f2ca9762dfcc7d1b1843129a3e4f351d1fe935dea2241c7b359c11ebc1d8`; source `775a9084-7743-43de-bace-55db9e45feb0` was recorded `AUTHORIZED` / `AUTHORIZED_URL`; exactly one idempotent job `5b9f7299-3f2f-46f1-8888-6e61e67f43c6` was queued `0/5`. | Blender Foundation CC BY 3.0 credit and exclusions apply; source rights are not campaign-specific clearance. |
| Hosted transcription | VERIFIED IN CLOUD | Operations run [`46301146048`](https://github.com/Ayushjaiswal0001/clipping/actions/runs/46301146048) logged the exact job `SUCCEEDED` in 1m52s. Separate readback [`46305179229`](https://github.com/Ayushjaiswal0001/clipping/actions/runs/46305179229) confirmed job `SUCCEEDED`, attempts `1/5`, transcript `6cb2bdda-0336-43e3-a9f1-10a789e5b730` `COMPLETE`, language `en`, 11 segments, and matching segment JSON SHA-256 `dc3fa57fd8fb15633657c3797313e1c9c52c21f1b398d6d16d46f3c825c93672` on both separate runners. | First attempt succeeded; no retry, dead-letter, or induced stale-lease recovery occurred. Segment text and timestamps are in the execution log. |
| Source attribution | VERIFIED IN CLOUD | Both readback jobs confirmed the source record remains `AUTHORIZED`, `AUTHORIZED_URL`, with the pinned source hash and CC BY 3.0 evidence. Required credit: `© copyright Blender Foundation | durian.blender.org`. | This does not establish campaign-specific acceptance. |
| Safety | VERIFIED IN CLOUD | Readback run performed SELECT-only queries on two hosted runners; storage probe, recovery, and worker jobs were skipped. Publishing, submission, and production flags remained false. | No publishing, campaign join/submission, or financial action is authorized. |
| Included Actions allowance | ESTIMATED, NOT LIVE | Last observed owner meter was `$0.16 / $12.00` included compute and `$0` billable spend before CI, ingestion, worker, and readback runs. Their rounded Linux time is estimated at ~9 min (~`$0.054`), implying roughly `$11.79` remains. | Current meter was not refreshed. Refresh before more hosted compute; never enable paid overages. |

## Required task register

Each task has exactly one status: `COMPLETE`, `BLOCKED`, or `NOT STARTED`.

| # | Task | Status | Evidence / remaining condition |
|---:|---|---|---|
| 1 | Fix worker recovery timing | COMPLETE | Queued worker uses an 8-hour lock lease, two hours beyond the workflow's 6-hour hard timeout; local recovery tests and CI pass. This uses a fixed lease, not periodic heartbeat renewal. |
| 2 | Configure Turso | COMPLETE | Authenticated remote migrations and transaction verified; separate smoke runs proved persistence. |
| 3 | Configure Tigris | COMPLETE | Private object probe passed upload/integrity/download/delete/absence; source upload also succeeded. Endpoint `https://t3.storage.dev`, bucket `clipforge-prod-media`, region `auto`. |
| 4 | Verify cloud infrastructure | COMPLETE | Turso and Tigris passed remote acceptance; source/job rows and transcript readback were verified remotely. |
| 5 | Run hosted worker | COMPLETE | Exactly one authorized job completed `SUCCEEDED`; two separate readers verified the `COMPLETE` transcript row, 11 segments, and stable content hash. |
| 6 | Real-media M3–M5 cloud acceptance | BLOCKED | Ingestion and transcription completed. Candidate editorial review, cloud rendering, and rendered-object retrieval remain outstanding. |
| 7 | Meta OAuth/account authorization | BLOCKED | App credentials and owner consent are absent; no OAuth grant was completed. |
| 8 | Campaign eligibility and payout terms | BLOCKED | Account eligibility, gated campaign terms, accepted-platform evidence, and actual payout remain unverified; states stay `UNKNOWN`/`UNRANKED`. |
| 9 | Campaign-specific media rights | BLOCKED | Sintel's CC BY 3.0 permits attributed copyright reuse but does not establish campaign acceptance. NASA/USGS remain `PENDING`. |
| 10 | Publishing dry-run readiness | COMPLETE | Existing hosted safety dry-run [`46268698801`](https://github.com/Ayushjaiswal0001/clipping/actions/runs/46268698801) passed without a Meta API request. Actual publishing stays disabled. |
| 11 | Analytics/revenue verification | NOT STARTED | No campaign was joined, no content submitted, and there is no genuine approval or payout evidence. Ledger revenue is unverified. |
| 12 | Final production release | BLOCKED | Full M3–M5 cloud pipeline, campaign/Meta owner gates, and production release criteria remain incomplete. |

## Transcript segments read from Turso

These 11 English segments were read from the persisted transcript in the first verifier job and confirmed by a second runner using the same transcript SHA-256. The source is Blender Foundation Sintel under CC BY 3.0; required credit is `© copyright Blender Foundation | durian.blender.org`.

See [the execution log](AUTONOMOUS_EXECUTION_LOG.md) for each timestamp and segment text.

No secrets were read or committed. No payment method, subscription, paid resource, or overage was enabled. No campaign was joined, no content was submitted or published, and no financial action occurred.
