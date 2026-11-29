# Next owner actions

ClipForge has no live Turso or R2 credentials, no Meta authorization, and no verified hosted-runner allowance. These are the next account-owner inputs needed for cloud acceptance.

1. **Confirm GitHub Actions allowance.** The billing API requires OAuth scope user; the current token lacks it. Check remaining included minutes and overage controls in the owner account, or authorize that scope. Keep manual workflows idle until the allowance is confirmed. The implementation push skipped the push-triggered CI job to avoid unknown hosted usage.
2. **Configure Turso.** Create a database in an account you control and add TURSO_DATABASE_URL and TURSO_AUTH_TOKEN as repository Actions secrets. Then run turso-smoke.yml and verify migration, write/read-back, transaction, reconnect, and a state marker from a separate workflow execution. Do not enable scheduled automation first.
3. **Configure persistent media storage only after reviewing billing.** If selecting Cloudflare R2, use a private Standard bucket, a bucket-scoped key, and spend alerts/limits. The documented included tier is 10 GB-month, 1 million Class A requests, 10 million Class B requests and free egress; overages can be billed. Add the endpoint, bucket and access keys as secrets. No bucket was provisioned.
4. **Verify rights and campaign eligibility.** Review account country, creator requirements, current payout evidence, campaign-specific asset rules, identifiable-person releases, music and other third-party rights. The NASA and USGS media records remain PENDING for publishing. No campaign has been joined or submitted.
5. **Configure Meta only if real account use is approved.** Supply the app ID, secret, redirect URI, encryption key and owner-initiated Instagram authorization. Keep publishing disabled until identity and permissions are verified.
6. **Choose an alert destination** only if external notifications are needed.

No purchase, publishing, campaign join, or submission is part of these setup actions.
