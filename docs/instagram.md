# Instagram / Meta integration

## Current status

The intended destination is @clipnest7876. Its name is non-secret configuration only. No Meta login, account lookup, token exchange, media upload, or real publication was attempted. CLIPFORGE_PUBLISHING_ENABLED defaults to false; the global database kill switch remains active.

## Code path

oauth.py implements single-use expiring OAuth state, the official Instagram Business Login authorization URL, code exchange, granted-scope checks, long-lived token exchange, /me identity/type checks, refresh-age checks, and Fernet-encrypted credential persistence. publishing.py implements guarded container creation, status polling, publication, and permalink retrieval. API calls are covered by mocks.

The code has no HTTP callback server, no guided CLI authorization setup, no Meta App ID/secret, no target-account confirmation from Meta, and no production media CDN. A public HTTPS video URL is required by Meta's publishing flow; current source/render storage is local only.

## Official flow checked

Current Business Login (https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-instagram-login/business-login), Get Started (https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-instagram-login/get-started), Content Publishing (https://developers.facebook.com/documentation/instagram-platform/content-publishing), and Graph API rate limit (https://developers.facebook.com/docs/graph-api/overview/rate-limiting/) documentation were checked on 27 November 2026.

Business Login uses the scopes instagram_business_basic and instagram_business_content_publish; the callback code is exchanged for a short-lived token and then a long-lived token. The account must be a professional Business or Media_Creator account. Content publishing creates a media container, checks its status, publishes it, and retrieves its permalink. Meta requires media at a public server for the documented publishing flow. The current publishing page states 100 API-published posts per rolling 24-hour period; ClipForge's configured limit is stricter (maximum three per day).

The publisher treats Meta throttling codes as non-retryable. Only bounded transient GETs are retried; a POST is never blindly replayed.

## Authorization still required

The account owner must configure a Meta Business app, App ID/Secret and exact redirect URI, supply a separate encryption key, complete OAuth, and verify that the API returns the intended username and supported account type. Any required Meta review/access level or Page Publishing Authorization must also be completed. Keep the global kill switch active and real publishing disabled until the owner explicitly authorizes a live publish.
