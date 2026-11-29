"""Typed environment configuration with fail-closed automation defaults."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit


class ConfigurationError(ValueError):
    """Raised when environment configuration is invalid or incomplete."""


def _parse_bool(name: str, raw_value: str | None, *, default: bool) -> bool:
    if raw_value is None:
        return default
    value = raw_value.strip().lower()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    raise ConfigurationError(f"{name} must be one of true/false, yes/no, on/off, or 1/0")


@dataclass(frozen=True, slots=True)
class Settings:
    """Runtime settings; secret fields are excluded from repr output."""

    database_url: str | None = None
    database_auth_token: str | None = field(default=None, repr=False)
    database_path: Path = Path(".data/clipforge.db")
    log_level: str = "INFO"
    discovery_enabled: bool = False
    production_enabled: bool = False
    publishing_enabled: bool = False
    analytics_enabled: bool = False
    submission_enabled: bool = False
    daily_reel_limit: int = 3
    instagram_target_username: str = "clipnest7876"
    media_storage_backend: str = "local"
    s3_endpoint_url: str | None = None
    s3_bucket: str | None = None
    s3_access_key_id: str | None = field(default=None, repr=False)
    s3_secret_access_key: str | None = field(default=None, repr=False)
    s3_region: str = "auto"

    def __post_init__(self) -> None:
        if bool(self.database_url) != bool(self.database_auth_token):
            raise ConfigurationError(
                "TURSO_DATABASE_URL and TURSO_AUTH_TOKEN must be configured together"
            )
        if self.database_url and not self.database_url.startswith(("libsql://", "https://")):
            raise ConfigurationError("TURSO_DATABASE_URL must use libsql:// or https://")
        token = self.database_auth_token
        if token:
            if re.match(r"(?i)^bearer(?:\s|$)", token):
                raise ConfigurationError(
                    "TURSO_AUTH_TOKEN must be the raw token, without a Bearer prefix"
                )
            if token[0] in "\"'" or token[-1] in "\"'":
                raise ConfigurationError(
                    "TURSO_AUTH_TOKEN must not include wrapping quotation marks"
                )
            if not re.fullmatch(r"[!-~]+", token):
                raise ConfigurationError(
                    "TURSO_AUTH_TOKEN must be visible ASCII on one line without whitespace"
                )
        normalized_level = self.log_level.upper()
        if normalized_level not in {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"}:
            raise ConfigurationError("CLIPFORGE_LOG_LEVEL must be a standard logging level")
        object.__setattr__(self, "log_level", normalized_level)
        if not 0 <= self.daily_reel_limit <= 3:
            raise ConfigurationError("CLIPFORGE_DAILY_REEL_LIMIT must be between 0 and 3")
        username = self.instagram_target_username.lstrip("@").strip()
        if not re.fullmatch(r"[A-Za-z0-9._]{1,30}", username):
            raise ConfigurationError("CLIPFORGE_INSTAGRAM_TARGET_USERNAME is invalid")
        object.__setattr__(self, "instagram_target_username", username)
        storage_backend = self.media_storage_backend.strip().lower()
        if storage_backend not in {"local", "r2"}:
            raise ConfigurationError("CLIPFORGE_MEDIA_STORAGE_BACKEND must be local or r2")
        object.__setattr__(self, "media_storage_backend", storage_backend)
        cloud_values = (
            self.s3_endpoint_url,
            self.s3_bucket,
            self.s3_access_key_id,
            self.s3_secret_access_key,
        )
        if storage_backend == "r2":
            if not all(cloud_values):
                raise ConfigurationError(
                    "R2 requires endpoint, bucket, access key ID and secret access key"
                )
            endpoint = urlsplit(self.s3_endpoint_url or "")
            if (
                endpoint.scheme != "https"
                or not endpoint.hostname
                or endpoint.username
                or endpoint.password
                or endpoint.query
                or endpoint.fragment
            ):
                raise ConfigurationError("R2 endpoint must be an HTTPS origin without credentials")
            if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]", self.s3_bucket or ""):
                raise ConfigurationError("R2 bucket name is invalid")
        elif any(cloud_values):
            raise ConfigurationError(
                "S3/R2 connection settings require CLIPFORGE_MEDIA_STORAGE_BACKEND=r2"
            )
        if not re.fullmatch(r"[A-Za-z0-9-]{1,32}", self.s3_region):
            raise ConfigurationError("CLIPFORGE_S3_REGION is invalid")

    @classmethod
    def from_env(
        cls,
        environ: Mapping[str, str] | None = None,
        *,
        project_root: Path | None = None,
    ) -> Settings:
        """Build validated settings from environment variables."""
        env = os.environ if environ is None else environ
        root = Path.cwd() if project_root is None else project_root
        path_value = env.get("CLIPFORGE_DATABASE_PATH", ".data/clipforge.db")
        database_path = Path(path_value).expanduser()
        if not database_path.is_absolute():
            database_path = root / database_path

        try:
            daily_limit = int(env.get("CLIPFORGE_DAILY_REEL_LIMIT", "3"))
        except ValueError as exc:
            raise ConfigurationError("CLIPFORGE_DAILY_REEL_LIMIT must be an integer") from exc

        return cls(
            database_url=env.get("TURSO_DATABASE_URL") or None,
            database_auth_token=env.get("TURSO_AUTH_TOKEN") or None,
            database_path=database_path,
            log_level=env.get("CLIPFORGE_LOG_LEVEL", "INFO"),
            discovery_enabled=_parse_bool(
                "CLIPFORGE_DISCOVERY_ENABLED",
                env.get("CLIPFORGE_DISCOVERY_ENABLED"),
                default=False,
            ),
            production_enabled=_parse_bool(
                "CLIPFORGE_PRODUCTION_ENABLED",
                env.get("CLIPFORGE_PRODUCTION_ENABLED"),
                default=False,
            ),
            publishing_enabled=_parse_bool(
                "CLIPFORGE_PUBLISHING_ENABLED",
                env.get("CLIPFORGE_PUBLISHING_ENABLED"),
                default=False,
            ),
            analytics_enabled=_parse_bool(
                "CLIPFORGE_ANALYTICS_ENABLED",
                env.get("CLIPFORGE_ANALYTICS_ENABLED"),
                default=False,
            ),
            submission_enabled=_parse_bool(
                "CLIPFORGE_SUBMISSION_ENABLED",
                env.get("CLIPFORGE_SUBMISSION_ENABLED"),
                default=False,
            ),
            daily_reel_limit=daily_limit,
            instagram_target_username=env.get(
                "CLIPFORGE_INSTAGRAM_TARGET_USERNAME", "clipnest7876"
            ),
            media_storage_backend=env.get("CLIPFORGE_MEDIA_STORAGE_BACKEND", "local"),
            s3_endpoint_url=env.get("CLIPFORGE_S3_ENDPOINT_URL") or None,
            s3_bucket=env.get("CLIPFORGE_S3_BUCKET") or None,
            s3_access_key_id=env.get("CLIPFORGE_S3_ACCESS_KEY_ID") or None,
            s3_secret_access_key=env.get("CLIPFORGE_S3_SECRET_ACCESS_KEY") or None,
            s3_region=env.get("CLIPFORGE_S3_REGION", "auto"),
        )

    @property
    def uses_remote_database(self) -> bool:
        return self.database_url is not None
