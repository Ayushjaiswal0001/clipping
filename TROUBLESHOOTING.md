# Troubleshooting

## Configuration or local database

```powershell
uv run --locked clipforge config check
uv run --locked clipforge db status
uv run --locked clipforge health
uv run --locked clipforge db migrate
```

If only one Turso variable is set, config validation fails. Remove both to use local SQLite, or set both correctly. Do not paste the token into a command or issue report.

## Campaign remains UNKNOWN

This is intentional when any required field is unavailable. Run campaigns refresh, campaigns inspect with the internal ID, and campaigns rank. The current static HTTP response may expose only a campaign title/teaser while details are rendered client-side. Do not infer fields from the campaign name, Instagram filter, reward maximum, or relative launch date. The adapter deliberately avoids /api/ and does not join campaigns.

## CPU transcription

Install the optional processing dependency set:

```powershell
uv sync --locked --extra dev --extra processing --extra integrations
uv run --locked clipforge doctor
```

The processing extra constrains PyAV to <19 because the current released faster-whisper decoder passes a keyword removed in PyAV 19. If a model download is interrupted, rerun the process command with network access; the partial Hugging Face cache is under the configured local model cache. Check disk space before the first small model download.

## Rendering or validation

Confirm ffmpeg and ffprobe are on PATH. Rendered assets require timed subtitles and a candidate that passes the review gate. If validation fails, inspect the error list from validate followed by the file path. Do not publish until the file is human-reviewed.

## Turso workflow fails

Check that both repository Actions secrets are present by name with gh secret list --repo Ayushjaiswal0001/clipping; GitHub never reveals existing values. Run the manual Turso smoke workflow and inspect its log. Rotate a suspect token rather than printing it.

## OAuth or publishing

There is no callback server, Meta app configuration, token, authorized account, or live API verification. publish --execute is expected to exit without sending a request while the kill switch is active or configuration is incomplete. Keep publishing disabled; never try an account password or browser cookie.
