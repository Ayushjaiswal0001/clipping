# Next owner actions

ClipForge remains **not production ready**. Before this continuation's local changes, fetched remote `main` was `778f12647f161ba0c7c5442b71440ff3b4798986` under authenticated account `Ayushjaiswal0001`. The last verified GitHub Actions budget page showed `$0.00` budget, `$0.00` spent, 100% used and **Usage blocked**; the current billing API requires unavailable OAuth scope `user`. Turso, `CLIPFORGE_S3_*`, and Meta credentials are absent; Meta authorization and campaign-specific eligibility are unverified.

1. **Keep hosted Actions idle while usage is blocked.** No workflow has been dispatched to attempt a workaround; latest observed recovery run was skipped at its job guard. If the owner later verifies an included zero-charge allowance and overage controls, run only the safe smoke workflows and inspect their logs. Do not raise the budget or enable paid overages as part of this work.
2. **Configure Turso only under a zero-cost account allowance.** Store `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN` as repository secrets; then run `turso-smoke.yml` to verify migrations, durable read/write, transaction, reconnect and a state marker across separate workflow executions. Scheduled automation remains disabled.
3. **Configure persistent object storage only after confirming no spend is possible.** Use a private bucket and scoped credentials; then run upload/download/integrity and cross-run recovery checks. No bucket was provisioned, and live operations are unverified.
4. **Verify campaign and source rights using provider evidence.** All 73 public campaign cards remain `UNKNOWN`/`UNRANKED`; no campaign was joined or submitted. NASA and USGS media remain `PENDING`. Sintel source reuse is licensed under CC BY 3.0 with attribution, but campaign acceptance is unverified.
5. **Meta authorization remains owner-controlled.** No credentials or Instagram grant are configured. Publishing stays disabled; no authorization or post was initiated.
6. **For local production QA, explicitly review each candidate before rendering** with `clipforge clips review <candidate-id> --decision approve|reject --actor <reviewer> --evidence <review-notes>`. This is an internal editorial record, not publishing or campaign authorization.

No purchase, publishing, campaign join, external submission, or budget change is part of these remaining actions.
