# Security policy

ClipForge is a local development implementation with guarded integrations. Its source code is not proof that external services have been authorized or tested.

## Credentials and sensitive data

- Never commit tokens, passwords, private keys, `.env` files, or user media.
- `.env.example` contains only blank placeholders and non-secret defaults.
- Put Turso, Meta, and encryption secrets in a supported secret manager or GitHub Actions Secrets. Do not put them in command arguments or logs.
- OAuth access tokens are excluded from object representations and encrypted at rest with Fernet. `CLIPFORGE_TOKEN_ENCRYPTION_KEY` must be managed separately. Do not run token persistence without it.
- The optional OAuth callback binds to `127.0.0.1`, applies a bounded request deadline and 16 KiB request cap, closes one-request connections, and suppresses request/error logging.
- GitHub Actions workflows use the `secrets` context and `contents: read` permissions. CI receives no production secrets. No secret values are present in the current private repository's Actions secret list.
- Rotate any credential that is exposed.

## Publishing and submissions

- Instagram publishing is disabled by default and remains unverified against a real Meta app or account.
- The global database kill switch is active by default. A configuration flag alone cannot bypass the publishing gates.
- No Content Rewards campaign join or submission automation exists. The 30-minute deadline is surfaced as an urgent manual task.
- Never use browser session cookies, account passwords, unofficial Instagram automation, or fabricated post/reward evidence.

## Rights and campaign evidence

- Local source ingestion defaults to `PENDING`; an operator must provide rights evidence before a source is publishing-ready.
- Public campaign discovery reads only the HTTPS Discover, campaign-detail, terms, and robots pages. The adapter follows robots rules, disallows `/api/`, rejects redirects, caps response size, and applies request timeouts/retries.
- The campaign HTML parser also caps nesting depth and total nodes. Its tree walking and text extraction are iterative, and the CLI escapes control and bidirectional-format characters in campaign names before printing.
- Campaign requirements and assets marked “visible once you join” are treated as `JOIN_REQUIRED`; ClipForge never joins a campaign.
- Unknown geography, eligibility, rights, currency, expiry, or payout information must remain unknown.

## Actions and budget

Operational scheduled jobs are gated by the repository variable `CLIPFORGE_AUTOMATION_ENABLED=true`. Leave it unset until remote database credentials are tested and the account's private-repository Actions allowance and overage settings are understood. Publishing and submission flags remain false even if read-only schedules are enabled.

Report security issues privately to the repository owner before public disclosure.
