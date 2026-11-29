"""Private local and S3-compatible media storage with checksum verification."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path, PurePosixPath
from typing import Any, Protocol
from urllib.parse import urlsplit

from clipforge.config import ConfigurationError, Settings

_KEY_PART = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,254}$")
_METADATA_KEY = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


class StorageError(RuntimeError):
    """Raised when a media object cannot be stored or verified."""


@dataclass(frozen=True, slots=True)
class StoredObject:
    key: str
    size_bytes: int
    sha256: str
    content_type: str | None
    metadata: dict[str, str]
    modified_at: datetime | None = None


class MediaStorage(Protocol):
    """Object operations required by ingestion and rendering."""

    backend: str

    def put_file(
        self,
        source: Path,
        key: str,
        *,
        content_type: str | None = None,
        metadata: dict[str, str] | None = None,
    ) -> StoredObject: ...

    def download_file(
        self,
        key: str,
        destination: Path,
        *,
        expected_sha256: str | None = None,
        expected_size: int | None = None,
    ) -> StoredObject: ...

    def head(self, key: str) -> StoredObject | None: ...

    def delete(self, key: str) -> None: ...


def validate_object_key(key: str) -> str:
    """Reject absolute, empty, or traversing object keys before filesystem/API use."""
    if not key or len(key) > 1024 or "\\" in key or key.startswith("/"):
        raise StorageError("Object key is invalid")
    parts = key.split("/")
    if any(part in {"", ".", ".."} or not _KEY_PART.fullmatch(part) for part in parts):
        raise StorageError("Object key is invalid")
    return key


def _validate_metadata(metadata: dict[str, str] | None) -> dict[str, str]:
    result: dict[str, str] = {}
    for key, value in (metadata or {}).items():
        normalized = key.lower()
        if not _METADATA_KEY.fullmatch(normalized) or not isinstance(value, str):
            raise StorageError("Object metadata contains an invalid key or value")
        if len(value.encode("utf-8")) > 512 or any(ord(char) < 32 for char in value):
            raise StorageError("Object metadata value exceeds safe limits")
        result[normalized] = value
    return result


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _verify_file(path: Path, digest: str | None, size: int | None) -> tuple[str, int]:
    actual_size = path.stat().st_size
    actual_digest = _sha256(path)
    if digest is not None and actual_digest != digest:
        raise StorageError("Downloaded object failed SHA-256 verification")
    if size is not None and actual_size != size:
        raise StorageError("Downloaded object failed size verification")
    return actual_digest, actual_size


class LocalFilesystemStorage:
    """Atomic local storage used for development and as a cloud processing cache."""

    backend = "local"

    def __init__(self, root: Path) -> None:
        requested_root = Path(root).expanduser()
        if requested_root.is_symlink():
            raise StorageError("Storage root must not be a symbolic link")
        self.root = requested_root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.metadata_root = self.root / ".clipforge-metadata"
        if self.metadata_root.is_symlink():
            raise StorageError("Storage metadata directory must not be a symbolic link")
        self.metadata_root.mkdir(exist_ok=True)
        try:
            self.metadata_root.resolve(strict=True).relative_to(self.root)
        except ValueError as exc:
            raise StorageError("Storage metadata escaped the configured root") from exc

    def path_for_key(self, key: str) -> Path:
        safe_key = validate_object_key(key)
        destination = (self.root / PurePosixPath(safe_key)).resolve()
        try:
            destination.relative_to(self.root)
        except ValueError as exc:
            raise StorageError("Object key escapes the configured storage root") from exc
        return destination

    def put_file(
        self,
        source: Path,
        key: str,
        *,
        content_type: str | None = None,
        metadata: dict[str, str] | None = None,
    ) -> StoredObject:
        source = Path(source).expanduser().resolve(strict=True)
        if not source.is_file() or source.stat().st_size == 0:
            raise StorageError("Source object is missing or empty")
        key = validate_object_key(key)
        extra = _validate_metadata(metadata)
        digest, size = _verify_file(source, None, None)
        destination = self.path_for_key(key)
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists():
            prior = self.head(key)
            if prior and prior.sha256 == digest and prior.size_bytes == size:
                return prior
            raise StorageError("Refusing to replace a different object at the same key")

        partial = destination.with_name(f".{destination.name}.{uuid.uuid4().hex}.partial")
        try:
            shutil.copyfile(source, partial)
            _verify_file(partial, digest, size)
            os.replace(partial, destination)
            now = datetime.now(UTC)
            info = StoredObject(key, size, digest, content_type, extra, now)
            self._write_metadata(info)
            return info
        except Exception:
            partial.unlink(missing_ok=True)
            raise

    def download_file(
        self,
        key: str,
        destination: Path,
        *,
        expected_sha256: str | None = None,
        expected_size: int | None = None,
    ) -> StoredObject:
        key = validate_object_key(key)
        source = self.path_for_key(key)
        if not source.is_file():
            raise StorageError("Stored object was not found")
        info = self.head(key)
        destination = Path(destination).expanduser()
        destination.parent.mkdir(parents=True, exist_ok=True)
        partial = destination.with_name(f".{destination.name}.{uuid.uuid4().hex}.partial")
        try:
            shutil.copyfile(source, partial)
            digest, size = _verify_file(
                partial,
                expected_sha256 or (info.sha256 if info else None),
                expected_size if expected_size is not None else (info.size_bytes if info else None),
            )
            os.replace(partial, destination)
            return StoredObject(
                key,
                size,
                digest,
                info.content_type if info else None,
                dict(info.metadata) if info else {},
                info.modified_at if info else None,
            )
        except Exception:
            partial.unlink(missing_ok=True)
            raise

    def head(self, key: str) -> StoredObject | None:
        key = validate_object_key(key)
        path = self.path_for_key(key)
        if not path.is_file():
            return None
        digest, size = _verify_file(path, None, None)
        metadata_path = self._metadata_path(key)
        content_type: str | None = None
        metadata: dict[str, str] = {}
        modified = datetime.fromtimestamp(path.stat().st_mtime, UTC)
        try:
            payload = json.loads(metadata_path.read_text(encoding="utf-8"))
            if payload.get("sha256") == digest and payload.get("size_bytes") == size:
                content_type = payload.get("content_type")
                metadata = _validate_metadata(payload.get("metadata", {}))
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            pass
        return StoredObject(key, size, digest, content_type, metadata, modified)

    def delete(self, key: str) -> None:
        path = self.path_for_key(key)
        path.unlink(missing_ok=True)
        self._metadata_path(key).unlink(missing_ok=True)

    def cleanup_partials(self, *, older_than: timedelta, now: datetime | None = None) -> int:
        cutoff = (now or datetime.now(UTC)).timestamp() - older_than.total_seconds()
        removed = 0
        for path in self.root.rglob("*.partial"):
            if path.is_symlink() or not path.is_file():
                continue
            try:
                path.resolve(strict=True).relative_to(self.root)
                if path.stat(follow_symlinks=False).st_mtime < cutoff:
                    path.unlink()
                    removed += 1
            except (OSError, ValueError):
                continue
        return removed

    def _metadata_path(self, key: str) -> Path:
        return self.metadata_root / f"{hashlib.sha256(key.encode('utf-8')).hexdigest()}.json"

    def _write_metadata(self, info: StoredObject) -> None:
        path = self._metadata_path(info.key)
        partial = path.with_name(f".{path.name}.{uuid.uuid4().hex}.partial")
        payload = {
            "sha256": info.sha256,
            "size_bytes": info.size_bytes,
            "content_type": info.content_type,
            "metadata": info.metadata,
        }
        try:
            partial.write_text(json.dumps(payload, sort_keys=True), encoding="utf-8")
            os.replace(partial, path)
        except Exception:
            partial.unlink(missing_ok=True)
            raise


class S3CompatibleStorage:
    """Private bucket storage for Cloudflare R2 and compatible S3 APIs.

    The client is lazy and optional. Credentials are sent only to the configured
    HTTPS endpoint; this class never sets public ACLs or prints client errors.
    """

    backend = "r2"

    def __init__(
        self,
        *,
        endpoint_url: str,
        bucket: str,
        access_key_id: str,
        secret_access_key: str,
        region: str = "auto",
        client: Any | None = None,
    ) -> None:
        endpoint = urlsplit(endpoint_url)
        if (
            endpoint.scheme != "https"
            or not endpoint.hostname
            or endpoint.username
            or endpoint.password
            or endpoint.query
            or endpoint.fragment
        ):
            raise ConfigurationError("Object storage endpoint must use HTTPS")
        valid_bucket = (
            re.fullmatch(r"[a-z0-9][a-z0-9.-]*[a-z0-9]", bucket)
            if isinstance(bucket, str)
            else None
        )
        if not bucket or len(bucket) > 63 or not valid_bucket:
            raise ConfigurationError("Object storage bucket name is invalid")
        if not access_key_id or not secret_access_key:
            raise ConfigurationError("Object storage credentials are incomplete")
        self.endpoint_url = endpoint_url.rstrip("/")
        self.bucket = bucket
        self._access_key_id = access_key_id
        self._secret_access_key = secret_access_key
        self.region = region
        self._client = client

    def put_file(
        self,
        source: Path,
        key: str,
        *,
        content_type: str | None = None,
        metadata: dict[str, str] | None = None,
    ) -> StoredObject:
        key = validate_object_key(key)
        source = Path(source).expanduser().resolve(strict=True)
        if not source.is_file() or source.stat().st_size == 0:
            raise StorageError("Source object is missing or empty")
        digest, size = _verify_file(source, None, None)
        extra = _validate_metadata(metadata)
        existing = self.head(key)
        if existing is not None:
            if existing.sha256 == digest and existing.size_bytes == size:
                return existing
            raise StorageError("Refusing to replace a different object at the same key")
        remote_key = self._remote_key(key)
        stored_metadata = {**extra, "sha256": digest}
        args: dict[str, Any] = {"Metadata": stored_metadata}
        if content_type:
            args["ContentType"] = content_type
        try:
            self._client_or_create().upload_file(
                str(source), self.bucket, remote_key, ExtraArgs=args
            )
            verified = self.head(key)
        except Exception as exc:
            raise StorageError(f"Object upload failed ({type(exc).__name__})") from exc
        if verified is None or verified.size_bytes != size or verified.sha256 != digest:
            raise StorageError("Uploaded object metadata did not match the source file")
        return verified

    def download_file(
        self,
        key: str,
        destination: Path,
        *,
        expected_sha256: str | None = None,
        expected_size: int | None = None,
    ) -> StoredObject:
        key = validate_object_key(key)
        info = self.head(key)
        if info is None:
            raise StorageError("Stored object was not found")
        if expected_sha256 is not None and info.sha256 != expected_sha256:
            raise StorageError("Stored object SHA-256 does not match the database record")
        if expected_size is not None and info.size_bytes != expected_size:
            raise StorageError("Stored object size does not match the database record")
        destination = Path(destination).expanduser()
        destination.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{destination.name}.", suffix=".partial", dir=destination.parent
        )
        os.close(descriptor)
        temporary = Path(temporary_name)
        try:
            self._client_or_create().download_file(
                self.bucket,
                self._remote_key(key),
                str(temporary),
            )
            digest, size = _verify_file(temporary, info.sha256, info.size_bytes)
            os.replace(temporary, destination)
            return StoredObject(
                key,
                size,
                digest,
                info.content_type,
                info.metadata,
                info.modified_at,
            )
        except StorageError:
            temporary.unlink(missing_ok=True)
            raise
        except Exception as exc:
            temporary.unlink(missing_ok=True)
            raise StorageError(f"Object download failed ({type(exc).__name__})") from exc

    def head(self, key: str) -> StoredObject | None:
        key = validate_object_key(key)
        try:
            response = self._client_or_create().head_object(
                Bucket=self.bucket,
                Key=self._remote_key(key),
            )
        except Exception as exc:
            status = getattr(getattr(exc, "response", {}), "get", lambda *_: None)(
                "ResponseMetadata", {}
            )
            status_code = status.get("HTTPStatusCode") if isinstance(status, dict) else None
            error_code = None
            response_data = getattr(exc, "response", None)
            if isinstance(response_data, dict):
                error_code = response_data.get("Error", {}).get("Code")
            if status_code == 404 or error_code in {"404", "NoSuchKey", "NotFound"}:
                return None
            raise StorageError(
                f"S3 HeadObject metadata request failed ({type(exc).__name__})"
            ) from exc
        metadata = _validate_metadata(response.get("Metadata", {}))
        digest = metadata.get("sha256")
        if not digest or not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise StorageError("Stored object has no valid SHA-256 metadata")
        modified = response.get("LastModified")
        if isinstance(modified, datetime) and modified.tzinfo is None:
            modified = modified.replace(tzinfo=UTC)
        return StoredObject(
            key,
            int(response.get("ContentLength", 0)),
            digest,
            response.get("ContentType"),
            {name: value for name, value in metadata.items() if name != "sha256"},
            modified if isinstance(modified, datetime) else None,
        )

    def delete(self, key: str) -> None:
        key = validate_object_key(key)
        try:
            self._client_or_create().delete_object(
                Bucket=self.bucket,
                Key=self._remote_key(key),
            )
        except Exception as exc:
            raise StorageError(f"Object deletion failed ({type(exc).__name__})") from exc

    def cleanup_partials(self, *, older_than: timedelta, now: datetime | None = None) -> int:
        """Remove only stale objects explicitly named as partials."""
        current = now or datetime.now(UTC)
        cutoff = current - older_than
        removed = 0
        client = self._client_or_create()
        continuation: str | None = None
        while True:
            args: dict[str, Any] = {"Bucket": self.bucket, "Prefix": "clipforge/"}
            if continuation:
                args["ContinuationToken"] = continuation
            try:
                result = client.list_objects_v2(**args)
                for item in result.get("Contents", []):
                    key = item.get("Key", "")
                    modified = item.get("LastModified")
                    if (
                        key.endswith(".partial")
                        and isinstance(modified, datetime)
                        and modified.replace(tzinfo=modified.tzinfo or UTC) < cutoff
                    ):
                        self.delete(key.removeprefix("clipforge/"))
                        removed += 1
                if not result.get("IsTruncated"):
                    return removed
                continuation = result.get("NextContinuationToken")
                if not continuation:
                    raise StorageError("Object listing omitted its continuation token")
            except StorageError:
                raise
            except Exception as exc:
                raise StorageError(f"Object cleanup failed ({type(exc).__name__})") from exc

    def _client_or_create(self) -> Any:
        if self._client is None:
            try:
                import boto3
                from botocore.config import Config
            except ImportError as exc:
                raise StorageError(
                    "R2 storage requires `uv sync --locked --extra storage`"
                ) from exc
            self._client = boto3.client(
                "s3",
                endpoint_url=self.endpoint_url,
                aws_access_key_id=self._access_key_id,
                aws_secret_access_key=self._secret_access_key,
                region_name=self.region,
                config=Config(
                    retries={"mode": "standard", "max_attempts": 4},
                    connect_timeout=10,
                    read_timeout=120,
                    s3={"addressing_style": "path"},
                ),
            )
        return self._client

    @staticmethod
    def _remote_key(key: str) -> str:
        return f"clipforge/{validate_object_key(key)}"


def build_media_storage(settings: Settings, root: Path) -> MediaStorage:
    """Create configured storage without ever including credentials in errors."""
    if settings.media_storage_backend == "local":
        return LocalFilesystemStorage(root)
    return S3CompatibleStorage(
        endpoint_url=settings.s3_endpoint_url or "",
        bucket=settings.s3_bucket or "",
        access_key_id=settings.s3_access_key_id or "",
        secret_access_key=settings.s3_secret_access_key or "",
        region=settings.s3_region,
    )
