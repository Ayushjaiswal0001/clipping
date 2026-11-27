# External blockers

Only the following require account-owner setup or outside-provider action. Do not commit credentials.

1. **Persistent database:** create a Turso database in an account you control, keep overages disabled for the zero-budget target, and add repository Actions secrets TURSO_DATABASE_URL and TURSO_AUTH_TOKEN. The owner-account secret list is empty. Run turso-smoke.yml and confirm write/read-back before enabling scheduled workflows.
2. **GitHub Actions usage:** the repo is private and standard hosted-runner usage draws from the owner account's included compute allowance; overage is billed. The billing API requires an OAuth `user` scope that the current token lacks. Confirm remaining allowance and an account budget/stop limit before dispatching further private-runner smoke jobs. Current scheduled jobs remain gated because no repository variable is configured.
3. **Instagram authorization:** create/configure a Meta Business app and supply its numeric App ID, App Secret, exact redirect URI, and token-encryption key through a secret manager. The account owner must complete official Business Login for @clipnest7876 and grant the required scopes. Publishing must remain disabled until account identity and API permissions are verified.
4. **Content Rewards eligibility and rights:** the owner must link and verify the Instagram account in Content Rewards, confirm age/country/creator requirements, and voluntarily review any campaign terms, hidden requirements, asset license, and third-party rights. ClipForge has not joined either campaign. No post will be submitted during M2.
5. **Persistent media storage:** choose and provision a storage bucket/account if cloud media processing is required. No provider or credentials are configured, and GitHub runners do not preserve local media between jobs.
6. **Authorized real-media test:** provide a source with documented rights for the intended account and campaign use, including recognizable people, music, and any third-party material. A NASA interview was processed locally for QA only; its rights record remains `PENDING` and it is not cleared for promotional or campaign use.
7. **External alerts:** choose an authorized notification destination and provide credentials only if an alert channel is wanted. Current submission urgency is visible through the CLI and manual workflow only.

No other setup or purchase is required to run local tests and synthetic media checks.
