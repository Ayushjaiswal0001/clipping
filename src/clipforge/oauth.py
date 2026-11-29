"""Instagram Login OAuth state handling and encrypted credential storage."""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from clipforge.campaigns.monitoring import parse_utc_datetime
from clipforge.db import Database

INSTAGRAM_LOGIN_URL = "https://www.instagram.com/oauth/authorize"
INSTAGRAM_TOKEN_URL = "https://api.instagram.com/oauth/access_token"
INSTAGRAM_GRAPH_BASE = "https://graph.instagram.com"
REQUIRED_INSTAGRAM_SCOPES = frozenset(
    {"instagram_business_basic", "instagram_business_content_publish"}
)


class OAuthError(RuntimeError):
    """Raised for invalid, expired or incomplete authorization state."""


@dataclass(frozen=True, slots=True)
class OAuthConfig:
    client_id: str
    redirect_uri: str
    target_username: str = "clipnest7876"
    api_version: str = "v27.0"
    client_secret: str = field(default="", repr=False)


@dataclass(frozen=True, slots=True)
class OAuthGrant:
    access_token: str = field(repr=False)
    user_id: str
    username: str
    scopes: tuple[str, ...]
    token_type: str
    expires_at: datetime | None
    account_type: str = "UNKNOWN"
    issued_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class StoredCredential:
    credential_id: str
    provider: str
    external_account_id: str
    username: str
    access_token: str = field(repr=False)
    scopes: tuple[str, ...]
    token_type: str
    expires_at: datetime | None
    status: str
    account_type: str
    issued_at: datetime


class MetaOAuth:
    """Single-use OAuth state and read-only Instagram Login account verification."""

    def __init__(
        self,
        database: Database,
        config: OAuthConfig,
        *,
        transport: Any | None = None,
    ) -> None:
        if not config.client_id.isdecimal():
            raise OAuthError("Instagram App ID must be a numeric string")
        redirect = urlsplit(config.redirect_uri)
        safe_https = (
            redirect.scheme == "https"
            and bool(redirect.hostname)
            and not redirect.username
            and not redirect.password
        )
        local_http = redirect.scheme == "http" and redirect.hostname in {
            "localhost",
            "127.0.0.1",
            "::1",
        }
        if not (safe_https or local_http):
            raise OAuthError("OAuth redirect URI must use HTTPS or localhost in development")
        self.database = database
        self.config = config
        self.transport = transport or _request_json

    def build_authorization_url(
        self, *, now: datetime | None = None, state_lifetime: timedelta = timedelta(minutes=10)
    ) -> tuple[str, str]:
        current = _utc(now or datetime.now(UTC))
        if state_lifetime <= timedelta(0) or state_lifetime > timedelta(minutes=30):
            raise ValueError("OAuth state lifetime must be between 0 and 30 minutes")
        state = secrets.token_urlsafe(32)
        state_hash = hashlib.sha256(state.encode()).hexdigest()
        connection = self.database.connect()
        try:
            connection.execute(
                "INSERT INTO oauth_states (state_hash, redirect_uri, created_at, expires_at) "
                "VALUES (?, ?, ?, ?)",
                (
                    state_hash,
                    self.config.redirect_uri,
                    current.isoformat(timespec="seconds"),
                    (current + state_lifetime).isoformat(timespec="seconds"),
                ),
            )
            connection.commit()
        finally:
            connection.close()
        query = urlencode(
            {
                "client_id": self.config.client_id,
                "redirect_uri": self.config.redirect_uri,
                "response_type": "code",
                "scope": ",".join(sorted(REQUIRED_INSTAGRAM_SCOPES)),
                "state": state,
            }
        )
        return f"{INSTAGRAM_LOGIN_URL}?{query}", state

    def consume_state(self, state: str, *, now: datetime | None = None) -> str:
        """Consume a state token exactly once and return its bound redirect URI."""
        current = _utc(now or datetime.now(UTC))
        state_hash = hashlib.sha256(state.encode()).hexdigest()
        connection = self.database.connect()
        try:
            connection.execute("BEGIN")
            row = connection.execute(
                "SELECT redirect_uri, expires_at, consumed_at FROM oauth_states "
                "WHERE state_hash = ?",
                (state_hash,),
            ).fetchone()
            if row is None or row[2] is not None:
                raise OAuthError("OAuth state is invalid or already used")
            expires_at = parse_utc_datetime(row[1])
            if expires_at is None or expires_at <= current:
                raise OAuthError("OAuth state has expired")
            connection.execute(
                "UPDATE oauth_states SET consumed_at = ? WHERE state_hash = ?",
                (current.isoformat(timespec="seconds"), state_hash),
            )
            connection.commit()
            return row[0]
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def exchange_code(
        self,
        *,
        code: str,
        state: str,
        now: datetime | None = None,
    ) -> OAuthGrant:
        """Exchange a callback code only when app credentials are explicitly supplied."""
        redirect_uri = self.consume_state(state, now=now)
        if not self.config.client_secret:
            raise OAuthError("Meta app secret is not configured; token exchange was not attempted")
        if not code.strip():
            raise OAuthError("Authorization code is required")
        response = self.transport(
            "POST",
            INSTAGRAM_TOKEN_URL,
            {
                "client_id": self.config.client_id,
                "client_secret": self.config.client_secret,
                "grant_type": "authorization_code",
                "redirect_uri": redirect_uri,
                "code": code.strip().removesuffix("#_"),
            },
            None,
        )
        short_grant = _unwrap_data(response)
        short_token = str(short_grant.get("access_token") or "")
        user_id = str(short_grant.get("user_id") or "")
        if not short_token or not user_id:
            raise OAuthError("Meta returned an incomplete token response")
        scopes = _parse_granted_scopes(short_grant.get("permissions") or short_grant.get("scope"))
        if not REQUIRED_INSTAGRAM_SCOPES.issubset(scopes):
            raise OAuthError("Meta token response did not verify the required granted scopes")

        long_response = self.transport(
            "GET",
            f"{INSTAGRAM_GRAPH_BASE}/access_token",
            {
                "grant_type": "ig_exchange_token",
                "client_secret": self.config.client_secret,
                "access_token": short_token,
            },
            None,
        )
        long_grant = _unwrap_data(long_response)
        access_token = str(long_grant.get("access_token") or "")
        if not access_token:
            raise OAuthError("Meta returned an incomplete long-lived token response")
        expires_at = _expiry_from_payload(long_grant, now=now)
        if expires_at is None:
            raise OAuthError("Meta did not provide an expiry for the long-lived token")

        profile = self.transport(
            "GET",
            f"{INSTAGRAM_GRAPH_BASE}/{self.config.api_version}/me",
            {"fields": "user_id,username,account_type"},
            access_token,
        )
        profile_data = _unwrap_data(profile)
        username = str(profile_data.get("username") or "")
        profile_user_id = profile_data.get("user_id") or profile_data.get("id")
        if not profile_user_id or str(profile_user_id) != user_id:
            raise OAuthError("OAuth account profile does not match the token account ID")
        if username.casefold() != self.config.target_username.casefold():
            raise OAuthError("Authorized Instagram account does not match the configured target")
        account_type = str(profile_data.get("account_type") or "UNKNOWN").upper()
        if account_type not in {"BUSINESS", "MEDIA_CREATOR", "CREATOR"}:
            raise OAuthError("Instagram account type is not verified as eligible for publishing")
        return OAuthGrant(
            access_token,
            user_id,
            username,
            scopes,
            str(long_grant.get("token_type") or "Bearer"),
            expires_at,
            account_type,
            _utc(now or datetime.now(UTC)),
        )

    def store_verified_grant(
        self,
        grant: OAuthGrant,
        *,
        vault: TokenVault,
        now: datetime | None = None,
    ) -> str:
        if grant.username.casefold() != self.config.target_username.casefold():
            raise OAuthError("Grant username does not match the configured target")
        if not REQUIRED_INSTAGRAM_SCOPES.issubset(grant.scopes):
            raise OAuthError("Grant is missing required Instagram permissions")
        if grant.account_type.upper() not in {"BUSINESS", "MEDIA_CREATOR", "CREATOR"}:
            raise OAuthError("Grant does not contain a verified professional account type")
        current = _utc(now or datetime.now(UTC))
        if grant.expires_at is not None and grant.expires_at <= current:
            raise OAuthError("Cannot store an expired Instagram token")
        account_id = str(uuid.uuid4())
        cipher = vault.encrypt(grant.access_token)
        key_id = vault.key_id
        connection = self.database.connect()
        try:
            connection.execute("BEGIN")
            existing = connection.execute(
                "SELECT id FROM oauth_credentials WHERE provider = 'instagram' "
                "AND external_account_id = ?",
                (grant.user_id,),
            ).fetchone()
            credential_id = existing[0] if existing else str(uuid.uuid4())
            connection.execute(
                "INSERT INTO oauth_credentials (id, provider, external_account_id, username, "
                "token_ciphertext, encryption_key_id, granted_scopes_json, token_type, "
                "expires_at, status, verified_at) VALUES (?, 'instagram', ?, ?, ?, ?, ?, ?, ?, "
                "'AUTHORIZED', ?) ON CONFLICT(provider, external_account_id) DO UPDATE SET "
                "username = excluded.username, token_ciphertext = excluded.token_ciphertext, "
                "encryption_key_id = excluded.encryption_key_id, "
                "granted_scopes_json = excluded.granted_scopes_json, "
                "token_type = excluded.token_type, expires_at = excluded.expires_at, "
                "status = 'AUTHORIZED', verified_at = excluded.verified_at, "
                "updated_at = CURRENT_TIMESTAMP",
                (
                    credential_id,
                    grant.user_id,
                    grant.username,
                    cipher,
                    key_id,
                    json.dumps(grant.scopes),
                    grant.token_type,
                    grant.expires_at.isoformat(timespec="seconds") if grant.expires_at else None,
                    current.isoformat(timespec="seconds"),
                ),
            )
            account = connection.execute(
                "SELECT id FROM instagram_accounts WHERE external_user_id = ?",
                (grant.user_id,),
            ).fetchone()
            instagram_account_id = account[0] if account else account_id
            connection.execute(
                "INSERT INTO instagram_accounts (id, external_user_id, username, account_type, "
                "authorization_status, authorized_at) VALUES (?, ?, ?, ?, 'AUTHORIZED', ?) "
                "ON CONFLICT(external_user_id) DO UPDATE SET "
                "username = excluded.username, account_type = excluded.account_type, "
                "authorization_status = 'AUTHORIZED', authorized_at = excluded.authorized_at, "
                "updated_at = CURRENT_TIMESTAMP",
                (
                    instagram_account_id,
                    grant.user_id,
                    grant.username,
                    grant.account_type.upper(),
                    current.isoformat(timespec="seconds"),
                ),
            )
            connection.commit()
            return credential_id
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def refresh_long_lived_grant(
        self,
        grant: OAuthGrant,
        *,
        now: datetime | None = None,
    ) -> OAuthGrant:
        """Refresh an existing long-lived token through Instagram's official endpoint."""
        current = _utc(now or datetime.now(UTC))
        if grant.issued_at is None or current - _utc(grant.issued_at) < timedelta(hours=24):
            raise OAuthError("Instagram token must be at least 24 hours old before refresh")
        if grant.expires_at is None or grant.expires_at <= current:
            raise OAuthError("Instagram token must still be valid to refresh")
        if "instagram_business_basic" not in grant.scopes:
            raise OAuthError("Instagram basic permission is required to refresh a token")
        response = self.transport(
            "GET",
            f"{INSTAGRAM_GRAPH_BASE}/refresh_access_token",
            {"grant_type": "ig_refresh_token", "access_token": grant.access_token},
            None,
        )
        payload = _unwrap_data(response)
        access_token = str(payload.get("access_token") or "")
        if not access_token:
            raise OAuthError("Meta returned an incomplete refreshed token response")
        expires_at = _expiry_from_payload(payload, now=now)
        if expires_at is None:
            raise OAuthError("Meta did not provide an expiry for the refreshed token")
        return OAuthGrant(
            access_token,
            grant.user_id,
            grant.username,
            grant.scopes,
            grant.token_type,
            expires_at,
            grant.account_type,
            current,
        )

    def refresh_stored_credential(
        self,
        database: Database,
        credential_id: str,
        *,
        vault: TokenVault,
        now: datetime | None = None,
    ) -> str:
        """Refresh and re-encrypt an eligible stored credential; no write API is called."""
        stored = vault.get_credential(database, credential_id, now=now)
        grant = OAuthGrant(
            stored.access_token,
            stored.external_account_id,
            stored.username,
            stored.scopes,
            stored.token_type,
            stored.expires_at,
            stored.account_type,
            stored.issued_at,
        )
        refreshed = self.refresh_long_lived_grant(grant, now=now)
        return self.store_verified_grant(refreshed, vault=vault, now=now)


class TokenVault:
    """Fernet token encryption; key material must be supplied through secret storage."""

    def __init__(self, key: str | bytes) -> None:
        try:
            from cryptography.fernet import Fernet
        except ImportError as exc:
            raise OAuthError(
                "Install the `integrations` extra for encrypted token storage"
            ) from exc
        key_bytes = key.encode() if isinstance(key, str) else key
        try:
            self._fernet = Fernet(key_bytes)
        except (TypeError, ValueError) as exc:
            raise OAuthError("Token encryption key must be a valid Fernet key") from exc
        self.key_id = hashlib.sha256(key_bytes).hexdigest()[:16]

    @classmethod
    def from_env(cls, environ: dict[str, str] | None = None) -> TokenVault:
        values = os.environ if environ is None else environ
        key = values.get("CLIPFORGE_TOKEN_ENCRYPTION_KEY")
        if not key:
            raise OAuthError("CLIPFORGE_TOKEN_ENCRYPTION_KEY is not configured")
        return cls(key)

    @staticmethod
    def generate_key() -> str:
        try:
            from cryptography.fernet import Fernet
        except ImportError as exc:
            raise OAuthError(
                "Install the `integrations` extra to generate an encryption key"
            ) from exc
        return Fernet.generate_key().decode()

    def encrypt(self, token: str) -> str:
        if not token:
            raise OAuthError("Cannot encrypt an empty access token")
        return self._fernet.encrypt(token.encode()).decode()

    def decrypt(self, ciphertext: str) -> str:
        try:
            return self._fernet.decrypt(ciphertext.encode()).decode()
        except Exception as exc:
            raise OAuthError("Credential ciphertext could not be decrypted") from exc

    def get_credential(
        self,
        database: Database,
        credential_id: str,
        *,
        now: datetime | None = None,
    ) -> StoredCredential:
        connection = database.connect()
        try:
            row = connection.execute(
                "SELECT c.id, c.provider, c.external_account_id, c.username, c.token_ciphertext, "
                "c.encryption_key_id, c.granted_scopes_json, c.token_type, c.expires_at, "
                "c.status, c.verified_at, a.account_type FROM oauth_credentials c "
                "LEFT JOIN instagram_accounts a ON a.external_user_id = c.external_account_id "
                "WHERE c.id = ?",
                (credential_id,),
            ).fetchone()
        finally:
            connection.close()
        if row is None:
            raise OAuthError("Credential was not found")
        if row[5] != self.key_id:
            raise OAuthError("Credential was encrypted with a different key")
        expires_at = parse_utc_datetime(row[8]) if row[8] else None
        status = row[9]
        current = _utc(now or datetime.now(UTC))
        if status != "AUTHORIZED" or (expires_at is not None and expires_at <= current):
            raise OAuthError("Credential is expired or revoked")
        return StoredCredential(
            row[0],
            row[1],
            row[2],
            row[3],
            self.decrypt(row[4]),
            tuple(json.loads(row[6])),
            row[7],
            expires_at,
            status,
            str(row[11] or "UNKNOWN"),
            parse_utc_datetime(row[10]) or datetime.min.replace(tzinfo=UTC),
        )


def _request_json(
    method: str,
    url: str,
    parameters: dict[str, str],
    access_token: str | None,
) -> dict[str, Any]:
    values = dict(parameters)
    headers: dict[str, str] = {}
    if access_token:
        headers["Authorization"] = f"Bearer {access_token}"
    if method.upper() == "GET":
        request = Request(f"{url}?{urlencode(values)}", headers=headers, method="GET")
    else:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        request = Request(
            url,
            data=urlencode(values).encode(),
            headers=headers,
            method=method.upper(),
        )
    try:
        with urlopen(request, timeout=20) as response:
            payload = json.loads(response.read(1_000_000))
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise OAuthError(f"Meta OAuth request failed ({type(exc).__name__})") from None
    if not isinstance(payload, dict):
        raise OAuthError("Meta OAuth returned an invalid JSON response")
    if "error" in payload:
        raise OAuthError("Meta OAuth rejected the request")
    return payload


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timestamp must include a timezone")
    return value.astimezone(UTC)


def _expiry_from_payload(payload: dict[str, Any], *, now: datetime | None) -> datetime | None:
    raw = payload.get("expires_in")
    if raw is None:
        return None
    try:
        seconds = int(raw)
    except (TypeError, ValueError) as exc:
        raise OAuthError("Meta returned an invalid token expiry") from exc
    if seconds <= 0:
        raise OAuthError("Meta returned an expired token")
    return _utc(now or datetime.now(UTC)) + timedelta(seconds=seconds)


def _unwrap_data(payload: dict[str, Any]) -> dict[str, Any]:
    """Normalize Meta's documented data-array envelopes without guessing entries."""
    data = payload.get("data")
    if data is None:
        return payload
    if not isinstance(data, list) or len(data) != 1 or not isinstance(data[0], dict):
        raise OAuthError("Meta returned an ambiguous or invalid data response")
    return data[0]


def _parse_granted_scopes(value: Any) -> tuple[str, ...]:
    if isinstance(value, str):
        values = re.split(r"[ ,]+", value.strip())
    elif isinstance(value, list):
        values = []
        for item in value:
            if isinstance(item, dict):
                if item.get("status") and str(item["status"]).upper() != "GRANTED":
                    continue
                values.append(str(item.get("permission") or ""))
            else:
                values.append(str(item))
    else:
        return ()
    return tuple(sorted({item for item in values if item}))
