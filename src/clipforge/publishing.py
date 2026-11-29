"""Fail-closed Instagram Graph publishing, with no implicit network side effects."""

from __future__ import annotations

import hashlib
import ipaddress
import json
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from clipforge.config import Settings
from clipforge.db import Database
from clipforge.oauth import (
    INSTAGRAM_GRAPH_BASE,
    REQUIRED_INSTAGRAM_SCOPES,
    TokenVault,
)
from clipforge.operations import record_usage


class PublishingBlocked(RuntimeError):
    """Raised when authorization, configuration or review gates are not satisfied."""


class MetaAPIError(RuntimeError):
    """Safe Graph API error classification without response payload/token leakage."""

    def __init__(self, category: str, *, http_status: int | None = None, code: str | None = None):
        self.category = category
        self.http_status = http_status
        self.code = code
        super().__init__(f"Meta request failed ({category})")


@dataclass(frozen=True, slots=True)
class PublishResult:
    status: str
    publication_id: str | None
    media_id: str | None = None
    permalink: str | None = None
    error_category: str | None = None
    simulated: bool = False


class InstagramPublisher:
    """Official Instagram Login API client; actual publish requires every gate."""

    def __init__(
        self,
        database: Database,
        settings: Settings,
        vault: TokenVault,
        *,
        api_version: str = "v27.0",
        transport: Any | None = None,
        sleep: Any = time.sleep,
    ) -> None:
        self.database = database
        self.settings = settings
        self.vault = vault
        self.api_version = api_version
        self.transport = transport or _graph_request
        self.sleep = sleep
        self._request_sequence = 0

    def approve_candidate(self, candidate_id: str, *, actor: str, evidence: str) -> str:
        """Persist explicit human review before an asset can enter the publish API."""
        actor = actor.strip()
        evidence = evidence.strip()
        if not actor or not evidence:
            raise ValueError("Publish approval requires an actor and review evidence")
        connection = self.database.connect()
        approval_id = str(uuid.uuid4())
        try:
            connection.execute(
                "INSERT INTO approvals (id, entity_type, entity_id, action, status, "
                "resolved_at, resolved_by, evidence) VALUES (?, 'clip_candidate', ?, "
                "'PUBLISH', 'APPROVED', ?, ?, ?)",
                (
                    approval_id,
                    candidate_id,
                    datetime.now(UTC).isoformat(timespec="seconds"),
                    actor,
                    evidence[:1000],
                ),
            )
            connection.commit()
            return approval_id
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def publish_candidate(
        self,
        *,
        account_id: str,
        campaign_id: str,
        candidate_id: str,
        rendered_asset_id: str,
        credential_id: str,
        media_url: str,
        caption: str,
        dry_run: bool = True,
        max_poll_attempts: int = 10,
        poll_interval_seconds: float = 2,
    ) -> PublishResult:
        """Validate gates, then publish once; ambiguous writes become manual-recovery tasks."""
        if max_poll_attempts < 1 or max_poll_attempts > 20:
            raise ValueError("max_poll_attempts must be between 1 and 20")
        if not 0 <= poll_interval_seconds <= 30:
            raise ValueError("poll_interval_seconds must be between 0 and 30")
        _validate_public_media_url(media_url)
        account = self._validate_publish_inputs(
            account_id=account_id,
            campaign_id=campaign_id,
            candidate_id=candidate_id,
            rendered_asset_id=rendered_asset_id,
            credential_id=credential_id,
        )
        if dry_run:
            return PublishResult("DRY_RUN", None, simulated=True)
        if not self.settings.publishing_enabled:
            raise PublishingBlocked("Instagram publishing is disabled by configuration")
        if self._global_kill_switch_active():
            raise PublishingBlocked("Global kill switch is active")

        credential = self.vault.get_credential(self.database, credential_id)
        if credential.provider != "instagram":
            raise PublishingBlocked("Credential is not an Instagram Login credential")
        if credential.external_account_id != account["external_user_id"]:
            raise PublishingBlocked("Credential does not belong to the selected account")
        if not REQUIRED_INSTAGRAM_SCOPES.issubset(credential.scopes):
            raise PublishingBlocked("Credential lacks the required publish permissions")
        if not account["authorized"]:
            raise PublishingBlocked("Target Instagram account is not authorized")

        daily_count = self._daily_publish_count(account_id)
        if daily_count >= self.settings.daily_reel_limit:
            raise PublishingBlocked("Configured daily publishing limit has been reached")
        idempotency_key = hashlib.sha256(
            f"{account_id}:{campaign_id}:{rendered_asset_id}".encode()
        ).hexdigest()
        existing = self._find_publication(idempotency_key)
        if existing is not None:
            if existing[1] == "PUBLISHED":
                return PublishResult("PUBLISHED", existing[0], existing[2], existing[3])
            return PublishResult(
                "ACTION_REQUIRED", existing[0], existing[2], existing[3], "AMBIGUOUS_PRIOR_ATTEMPT"
            )
        publication_id = self._begin_publication(
            account_id=account_id,
            campaign_id=campaign_id,
            candidate_id=candidate_id,
            rendered_asset_id=rendered_asset_id,
            idempotency_key=idempotency_key,
        )
        try:
            container = self._api_request(
                publication_id,
                "POST",
                f"{INSTAGRAM_GRAPH_BASE}/{self.api_version}/{account['external_user_id']}/media",
                {
                    "media_type": "REELS",
                    "video_url": media_url,
                    "caption": caption,
                    "share_to_feed": "true",
                },
                credential.access_token,
            )
            container_id = str(container.get("id") or "")
            if not container_id:
                raise MetaAPIError("invalid_container_response")
            self._update_publication(publication_id, "CONTAINER_CREATED", container_id=container_id)
            ready = False
            for attempt in range(max_poll_attempts):
                state = self._api_request(
                    publication_id,
                    "GET",
                    f"{INSTAGRAM_GRAPH_BASE}/{self.api_version}/{container_id}",
                    {"fields": "status_code,status"},
                    credential.access_token,
                )
                status = str(state.get("status_code") or state.get("status") or "").upper()
                if status in {"FINISHED", "PUBLISHED"}:
                    ready = True
                    break
                if status in {"ERROR", "EXPIRED"}:
                    self._update_publication(
                        publication_id,
                        "FAILED",
                        error_code=f"CONTAINER_{status}",
                    )
                    return PublishResult(
                        "FAILED", publication_id, error_category=f"CONTAINER_{status}"
                    )
                self._update_publication(publication_id, "PROCESSING")
                if attempt + 1 < max_poll_attempts:
                    self.sleep(poll_interval_seconds)
            if not ready:
                self._update_publication(
                    publication_id, "ACTION_REQUIRED", error_code="PROCESSING_TIMEOUT"
                )
                return PublishResult(
                    "ACTION_REQUIRED", publication_id, error_category="PROCESSING_TIMEOUT"
                )
            self._update_publication(publication_id, "PUBLISHING")
            published = self._api_request(
                publication_id,
                "POST",
                f"{INSTAGRAM_GRAPH_BASE}/{self.api_version}/"
                f"{account['external_user_id']}/media_publish",
                {"creation_id": container_id},
                credential.access_token,
            )
            media_id = str(published.get("id") or "")
            if not media_id:
                self._update_publication(
                    publication_id, "ACTION_REQUIRED", error_code="PUBLISH_RESPONSE_MISSING_ID"
                )
                return PublishResult(
                    "ACTION_REQUIRED", publication_id, error_category="PUBLISH_RESPONSE_MISSING_ID"
                )
            media = self._api_request(
                publication_id,
                "GET",
                f"{INSTAGRAM_GRAPH_BASE}/{self.api_version}/{media_id}",
                {"fields": "id,permalink,timestamp"},
                credential.access_token,
            )
            permalink = str(media.get("permalink") or "")
            if not permalink.startswith("https://www.instagram.com/"):
                self._update_publication(
                    publication_id,
                    "ACTION_REQUIRED",
                    media_id=media_id,
                    error_code="PERMALINK_UNVERIFIED",
                )
                return PublishResult(
                    "ACTION_REQUIRED",
                    publication_id,
                    media_id,
                    error_category="PERMALINK_UNVERIFIED",
                )
            self._update_publication(
                publication_id,
                "PUBLISHED",
                media_id=media_id,
                permalink=permalink,
                published_at=datetime.now(UTC).isoformat(timespec="seconds"),
            )
            return PublishResult("PUBLISHED", publication_id, media_id, permalink)
        except MetaAPIError as exc:
            self._update_publication(
                publication_id,
                "ACTION_REQUIRED",
                error_code=exc.category.upper(),
            )
            return PublishResult("ACTION_REQUIRED", publication_id, error_category=exc.category)

    def _api_request(
        self,
        publication_id: str,
        method: str,
        url: str,
        parameters: dict[str, str],
        access_token: str,
    ) -> dict[str, Any]:
        attempts = 3 if method.upper() == "GET" else 1
        for attempt in range(attempts):
            sequence = self._request_sequence
            self._request_sequence += 1
            record_usage(
                self.database,
                quota_key="remote_api_requests",
                quantity=1,
                unit="request",
                idempotency_key=f"meta:{publication_id}:{sequence}",
                entity_id=publication_id,
                evidence=f"Outbound {method.upper()} to Meta Graph API",
            )
            try:
                return self.transport(method, url, parameters, access_token)
            except MetaAPIError as exc:
                retryable_read = method.upper() == "GET" and exc.category in {
                    "SERVER_ERROR",
                    "TRANSIENT_GRAPH_ERROR",
                    "NETWORK_OR_RESPONSE_UNKNOWN",
                }
                if not retryable_read or attempt + 1 >= attempts:
                    raise
                self.sleep(min(0.5 * (2**attempt), 2.0))
        raise AssertionError("bounded Meta read retry loop ended unexpectedly")

    def _validate_publish_inputs(
        self,
        *,
        account_id: str,
        campaign_id: str,
        candidate_id: str,
        rendered_asset_id: str,
        credential_id: str,
    ) -> dict[str, Any]:
        connection = self.database.connect()
        try:
            row = connection.execute(
                "SELECT a.id, a.external_user_id, a.username, a.account_type, "
                "a.authorization_status, c.eligibility_status, c.accepting_clips, "
                "c.expiry_status, c.lifecycle_status, c.rights_verification_status, "
                "cc.quality_status, src.authorization_status, src.authorization_evidence, "
                "ra.subtitle_burned_in, ra.width, ra.height, rj.status, "
                "c.allowed_platforms_json "
                "FROM instagram_accounts a JOIN campaigns c ON c.id = ? "
                "JOIN clip_candidates cc ON cc.id = ? "
                "JOIN ingested_sources src ON src.id = cc.source_id "
                "JOIN render_jobs rj ON rj.candidate_id = cc.id "
                "JOIN rendered_assets ra ON ra.render_job_id = rj.id "
                "WHERE a.id = ? AND ra.id = ?",
                (campaign_id, candidate_id, account_id, rendered_asset_id),
            ).fetchone()
            if row is None:
                raise PublishingBlocked("Account, campaign, candidate or rendered asset is missing")
            expected = self.settings.instagram_target_username.casefold()
            if str(row[2]).casefold() != expected:
                raise PublishingBlocked("Selected account is not the configured Instagram target")
            if row[4] != "AUTHORIZED" or row[3] not in {"PROFESSIONAL", "CREATOR", "BUSINESS"}:
                raise PublishingBlocked("Target account is not an authorized professional account")
            if row[5] != "ELIGIBLE" or row[6] != 1 or row[7] == "EXPIRED":
                raise PublishingBlocked("Campaign eligibility or lifecycle is not verified")
            if row[8] not in {"ACTIVE", "APPROVED"} or row[9] != "VERIFIED":
                raise PublishingBlocked("Campaign is not active or rights are not verified")
            try:
                allowed_platforms = json.loads(row[17])
            except (TypeError, json.JSONDecodeError) as exc:
                raise PublishingBlocked("Campaign platform requirements are invalid") from exc
            if not isinstance(allowed_platforms, list) or not any(
                isinstance(platform, str) and platform.strip().casefold() == "instagram"
                for platform in allowed_platforms
            ):
                raise PublishingBlocked("Campaign has no verified Instagram platform eligibility")
            if row[10] != "READY":
                raise PublishingBlocked("Clip candidate has not passed quality review")
            if row[11] != "AUTHORIZED" or not row[12]:
                raise PublishingBlocked("Source rights are not confirmed")
            if row[13] != 1 or (row[14], row[15]) != (1080, 1920) or row[16] != "SUCCEEDED":
                raise PublishingBlocked("Rendered asset has not passed portrait video validation")
            approval = connection.execute(
                "SELECT 1 FROM approvals WHERE entity_type = 'clip_candidate' "
                "AND entity_id = ? AND action = 'PUBLISH' AND status = 'APPROVED' "
                "ORDER BY resolved_at DESC LIMIT 1",
                (candidate_id,),
            ).fetchone()
            if approval is None:
                raise PublishingBlocked("Explicit human publishing approval is required")
            return {
                "id": row[0],
                "external_user_id": row[1],
                "username": row[2],
                "authorized": row[4] == "AUTHORIZED",
            }
        finally:
            connection.close()

    def _global_kill_switch_active(self) -> bool:
        connection = self.database.connect()
        try:
            row = connection.execute(
                "SELECT value_json FROM system_settings WHERE key = 'global_kill_switch'"
            ).fetchone()
        finally:
            connection.close()
        if row is None:
            return True
        try:
            return bool(json.loads(row[0]))
        except (TypeError, json.JSONDecodeError):
            return True

    def _daily_publish_count(self, account_id: str) -> int:
        today = datetime.now(UTC).date().isoformat()
        connection = self.database.connect()
        try:
            return int(
                connection.execute(
                    "SELECT COUNT(*) FROM instagram_publications "
                    "WHERE account_id = ? AND status = 'PUBLISHED' "
                    "AND substr(published_at, 1, 10) = ?",
                    (account_id, today),
                ).fetchone()[0]
            )
        finally:
            connection.close()

    def _find_publication(self, idempotency_key: str) -> tuple[Any, ...] | None:
        connection = self.database.connect()
        try:
            return connection.execute(
                "SELECT id, status, media_id, permalink FROM instagram_publications "
                "WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
        finally:
            connection.close()

    def _begin_publication(
        self,
        *,
        account_id: str,
        campaign_id: str,
        candidate_id: str,
        rendered_asset_id: str,
        idempotency_key: str,
    ) -> str:
        publication_id = str(uuid.uuid4())
        connection = self.database.connect()
        try:
            connection.execute("BEGIN")
            connection.execute(
                "INSERT INTO instagram_publications (id, account_id, campaign_id, "
                "candidate_id, rendered_asset_id, idempotency_key, status) "
                "VALUES (?, ?, ?, ?, ?, ?, 'ACTION_REQUIRED')",
                (
                    publication_id,
                    account_id,
                    campaign_id,
                    candidate_id,
                    rendered_asset_id,
                    idempotency_key,
                ),
            )
            self._event(connection, publication_id, "PUBLISH_REQUEST", "ACTION_REQUIRED")
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
        return publication_id

    def _update_publication(
        self,
        publication_id: str,
        status: str,
        *,
        container_id: str | None = None,
        media_id: str | None = None,
        permalink: str | None = None,
        published_at: str | None = None,
        error_code: str | None = None,
    ) -> None:
        connection = self.database.connect()
        try:
            connection.execute("BEGIN")
            connection.execute(
                "UPDATE instagram_publications SET status = ?, "
                "container_id = COALESCE(?, container_id), media_id = COALESCE(?, media_id), "
                "permalink = COALESCE(?, permalink), published_at = COALESCE(?, published_at), "
                "last_error_code = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (
                    status,
                    container_id,
                    media_id,
                    permalink,
                    published_at,
                    error_code,
                    publication_id,
                ),
            )
            self._event(connection, publication_id, status, status, {"error_code": error_code})
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    @staticmethod
    def _event(
        connection: Any,
        publication_id: str,
        event_type: str,
        status: str,
        evidence: dict[str, object] | None = None,
    ) -> None:
        connection.execute(
            "INSERT INTO publishing_events (id, publication_id, event_type, status, evidence_json) "
            "VALUES (?, ?, ?, ?, ?)",
            (str(uuid.uuid4()), publication_id, event_type, status, json.dumps(evidence or {})),
        )


def _validate_public_media_url(value: str) -> None:
    parts = urlsplit(value)
    hostname = (parts.hostname or "").lower()
    try:
        address = ipaddress.ip_address(hostname)
        if not address.is_global:
            raise PublishingBlocked(
                "Meta publishing requires an HTTPS-hosted, globally reachable media host"
            )
    except ValueError:
        pass
    if (
        parts.scheme != "https"
        or not hostname
        or parts.username
        or parts.password
        or hostname in {"localhost", "localhost.localdomain"}
    ):
        raise PublishingBlocked(
            "Meta publishing requires an HTTPS-hosted, globally reachable public media URL"
        )


def _graph_request(
    method: str,
    url: str,
    parameters: dict[str, str],
    access_token: str,
) -> dict[str, Any]:
    values = dict(parameters)
    headers = {"Authorization": f"Bearer {access_token}"}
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
        with urlopen(request, timeout=30) as response:
            payload = json.loads(response.read(1_000_000))
            status = response.status
    except HTTPError as exc:
        category = (
            "RATE_LIMITED"
            if exc.code == 429
            else "SERVER_ERROR"
            if exc.code >= 500
            else "HTTP_ERROR"
        )
        raise MetaAPIError(category, http_status=exc.code) from None
    except (URLError, TimeoutError, json.JSONDecodeError):
        raise MetaAPIError("NETWORK_OR_RESPONSE_UNKNOWN") from None
    if not isinstance(payload, dict):
        raise MetaAPIError("INVALID_JSON_RESPONSE", http_status=status)
    if "error" in payload:
        raw = payload["error"] if isinstance(payload["error"], dict) else {}
        code = str(raw.get("code") or "")
        category = (
            "TOKEN_EXPIRED"
            if code == "190"
            else "PERMISSION_DENIED"
            if code in {"10", "200"}
            else "RATE_LIMITED"
            if code in {"4", "17", "32", "613", "80002"}
            else "TRANSIENT_GRAPH_ERROR"
            if raw.get("is_transient") is True
            else "GRAPH_ERROR"
        )
        raise MetaAPIError(category, http_status=status, code=code)
    return payload
