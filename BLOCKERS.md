# External blockers

Only the following require account-owner setup or outside-provider action. Do not commit credentials.

1. **GitHub repository access:** authenticated GitHub API calls and `git push --dry-run` currently return 404 for the configured remote. Confirm the repository path and authenticate an account with access before pushing the local commit or checking Actions configuration. Repository privacy was confirmed earlier but could not be rechecked in this session.
2. **Persistent database:** create a Turso database in an account you control, keep overages disabled for the zero-budget target, and add repository Actions secrets TURSO_DATABASE_URL and TURSO_AUTH_TOKEN. No credentials were supplied. The latest Actions secret inventory request returned 404, so the current remote inventory could not be verified. Run turso-smoke.yml and confirm write/read-back before enabling scheduled workflows.
3. **Instagram authorization:** create/configure a Meta Business app and supply its numeric App ID, App Secret, exact redirect URI, and token-encryption key through a secret manager. The account owner must complete official Business Login for @clipnest7876 and grant the required scopes. Publishing must remain disabled until account identity and API permissions are verified.
4. **Content Rewards eligibility and rights:** the owner must link and verify the Instagram account in Content Rewards, confirm age/country/creator requirements, and voluntarily review any campaign terms, hidden requirements, asset license, and third-party rights. ClipForge has not joined either campaign. No post will be submitted during M2.
5. **Persistent media storage:** choose and provision a storage bucket/account if cloud media processing is required. No provider or credentials are configured, and GitHub runners do not preserve local media between jobs.
6. **External alerts:** choose an authorized notification destination and provide credentials only if an alert channel is wanted. Current submission urgency is visible through the CLI and manual workflow only.

No other setup or purchase is required to run local tests and synthetic media checks.
