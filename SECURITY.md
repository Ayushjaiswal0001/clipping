# Security policy

ClipForge is not production-ready. Only the M1 foundation exists; publishing, source fetching, external campaign integrations, and the dashboard are not implemented.

## Credential handling

- Never commit access tokens, passwords, database auth tokens, or `.env` files.
- Keep production credentials in GitHub Actions secrets or an approved secret manager.
- Do not put credentials in application tables, command-line arguments, or logs.
- Rotate credentials if they are exposed.
- The current database connector reads `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN` from environment variables. Its config repr intentionally omits the auth token.

## Runtime safety

- `CLIPFORGE_PUBLISHING_ENABLED` defaults to `false`; all automation switches default to `false`.
- Enabling a configuration switch does not implement or authorize an external operation.
- No campaign or source asset may be processed until rights and campaign eligibility checks exist.
- CI has read-only repository permissions and does not expose secrets to pull requests.

## Reporting

Do not put credentials or personal data in bug reports. Report security issues privately to the repository owner before public disclosure.
