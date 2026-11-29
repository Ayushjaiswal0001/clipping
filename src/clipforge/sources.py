"""Rights-aware ingestion of user-provided local media files."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import uuid
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Literal

from clipforge.db import Database
from clipforge.operations import check_quota, record_usage
from clipforge.storage import LocalFilesystemStorage, MediaStorage, StorageError

AuthorizationStatus = Literal["PENDING", "AUTHORIZED", "BLOCKED"]
SourceKind = Literal["USER_PROVIDED", "CAMPAIGN_PROVIDED", "AUTHORIZED_URL"]
SUPPORTED_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}


class SourceValidationError(ValueError):
    """Raised when an input is not a safe, supported local video file."""


@dataclass(frozen=True, slots=True)
class SourceAsset:
    source_id: str
    sha256: str
    original_name: str
    storage_path: Path
    file_size_bytes: int
    duration_seconds: float
    width: int
    height: int
    has_audio: bool
    authorization_status: AuthorizationStatus
    authorization_evidence: str | None
    storage_backend: str = "local"
    storage_key: str | None = None
    source_kind: SourceKind = "USER_PROVIDED"

    @property
    def publishing_ready(self) -> bool:
        return self.authorization_status == "AUTHORIZED" and bool(self.authorization_evidence)


def ingest_local_video(
    database: Database,
    source_path: Path,
    *,
    storage_root: Path,
    max_file_bytes: int = 2_000_000_000,
    max_duration_seconds: float = 3600,
    authorization_status: AuthorizationStatus = "PENDING",
    authorization_evidence: str | None = None,
    rights_confirmed: bool = False,
    source_kind: SourceKind = "USER_PROVIDED",
    storage: MediaStorage | None = None,
) -> SourceAsset:
    """Validate, hash, deduplicate and copy a local video into storage.

    This accepts filesystem paths only; it never fetches URLs or external content.
    Processing may happen while rights are pending, but `publishing_ready` remains
    false until explicit evidence accompanies an authorized status.
    """
    if authorization_status not in {"PENDING", "AUTHORIZED", "BLOCKED"}:
        raise SourceValidationError("Unsupported authorization status")
    if source_kind not in {"USER_PROVIDED", "CAMPAIGN_PROVIDED", "AUTHORIZED_URL"}:
        raise SourceValidationError("Unsupported source kind")
    evidence = authorization_evidence.strip() if authorization_evidence else None
    if authorization_status == "AUTHORIZED" and (not rights_confirmed or not evidence):
        raise SourceValidationError(
            "AUTHORIZED requires --rights-confirmed and a concise rights evidence note"
        )
    if authorization_status == "BLOCKED" and not evidence:
        raise SourceValidationError("BLOCKED sources require a reason")

    path = Path(source_path).expanduser().resolve(strict=True)
    if not path.is_file() or path.suffix.lower() not in SUPPORTED_SUFFIXES:
        raise SourceValidationError("Input must be a supported local video file")
    size = path.stat().st_size
    if size <= 0 or size > max_file_bytes:
        raise SourceValidationError("Video size is empty or exceeds the configured limit")
    metadata = probe_video(path)
    if metadata["duration_seconds"] <= 0 or metadata["duration_seconds"] > max_duration_seconds:
        raise SourceValidationError("Video duration is empty or exceeds the configured limit")

    digest = _sha256(path)
    connection = database.connect()
    try:
        existing = connection.execute(
            "SELECT id, original_name, storage_path, file_size_bytes, duration_seconds, "
            "width, height, has_audio, authorization_status, authorization_evidence, "
            "storage_backend, storage_key "
            "FROM ingested_sources WHERE sha256 = ?",
            (digest,),
        ).fetchone()
        if existing is not None:
            return get_source(
                database,
                existing[0],
                storage=storage,
                storage_root=Path(storage_root),
            )

        check_quota(database, "source_duration_seconds", float(metadata["duration_seconds"]))
        check_quota(database, "storage_bytes_added", float(size))
        source_id = str(uuid.uuid4())
        object_key = f"sources/{source_id}{path.suffix.lower()}"
        selected_storage = storage or LocalFilesystemStorage(Path(storage_root))
        cache_storage = (
            selected_storage
            if selected_storage.backend == "local"
            else LocalFilesystemStorage(Path(storage_root).expanduser().resolve() / "cache")
        )
        destination = cache_storage.path_for_key(object_key)
        content_type = "video/mp4" if path.suffix.lower() == ".mp4" else "video/*"
        try:
            cache_storage.put_file(
                path,
                object_key,
                content_type=content_type,
                metadata={"source-id": source_id},
            )
            if selected_storage.backend != "local":
                selected_storage.put_file(
                    destination,
                    object_key,
                    content_type=content_type,
                    metadata={"source-id": source_id},
                )
        except StorageError as exc:
            cache_storage.delete(object_key)
            raise SourceValidationError(
                "Media storage failed to verify the ingested source"
            ) from exc
        stored_path = (
            str(destination)
            if selected_storage.backend == "local"
            else str(PurePosixPath("cache") / PurePosixPath(object_key))
        )
        try:
            connection.execute(
                "INSERT INTO ingested_sources (id, sha256, original_name, storage_path, "
                "media_type, file_size_bytes, duration_seconds, width, height, "
                "has_audio, authorization_status, authorization_evidence, storage_backend, "
                "storage_key, source_kind) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    source_id,
                    digest,
                    path.name,
                    stored_path,
                    "video",
                    size,
                    metadata["duration_seconds"],
                    metadata["width"],
                    metadata["height"],
                    int(metadata["has_audio"]),
                    authorization_status,
                    evidence,
                    selected_storage.backend,
                    object_key,
                    source_kind,
                ),
            )
            connection.commit()
        except Exception:
            connection.rollback()
            try:
                selected_storage.delete(object_key)
            except StorageError:
                pass
            cache_storage.delete(object_key)
            raise
        record_usage(
            database,
            quota_key="source_duration_seconds",
            quantity=float(metadata["duration_seconds"]),
            unit="seconds",
            idempotency_key=f"source-duration:{digest}",
            entity_id=source_id,
            evidence=f"Local ffprobe duration; source sha256={digest}",
        )
        record_usage(
            database,
            quota_key="storage_bytes_added",
            quantity=float(size),
            unit="bytes",
            idempotency_key=f"source-storage:{digest}",
            entity_id=source_id,
            evidence=f"Ingested source sha256={digest}",
        )
        return SourceAsset(
            source_id,
            digest,
            path.name,
            destination,
            size,
            metadata["duration_seconds"],
            metadata["width"],
            metadata["height"],
            metadata["has_audio"],
            authorization_status,
            evidence,
            selected_storage.backend,
            object_key,
            source_kind,
        )
    finally:
        connection.close()


def authorize_source(
    database: Database,
    source_id: str,
    *,
    evidence: str,
    rights_confirmed: bool,
) -> None:
    """Record the operator's affirmative rights attestation for an ingested asset."""
    note = evidence.strip()
    if not rights_confirmed or not note:
        raise SourceValidationError("Rights confirmation and evidence are required")
    connection = database.connect()
    try:
        cursor = connection.execute(
            "UPDATE ingested_sources SET authorization_status = 'AUTHORIZED', "
            "authorization_evidence = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (note[:1000], source_id),
        )
        if cursor.rowcount != 1:
            raise SourceValidationError("Source was not found")
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def get_source(
    database: Database,
    source_id: str,
    *,
    storage: MediaStorage | None = None,
    storage_root: Path | None = None,
) -> SourceAsset:
    connection = database.connect()
    try:
        row = connection.execute(
            "SELECT id, sha256, original_name, storage_path, file_size_bytes, "
            "duration_seconds, width, height, has_audio, authorization_status, "
            "authorization_evidence, storage_backend, storage_key, source_kind "
            "FROM ingested_sources WHERE id = ?",
            (source_id,),
        ).fetchone()
    finally:
        connection.close()
    if row is None:
        raise SourceValidationError("Source was not found")
    stored_path = Path(row[3]).expanduser()
    if not stored_path.is_absolute():
        stored_path = Path(storage_root or Path.cwd()).expanduser() / stored_path
    if storage is not None and row[12] and not stored_path.is_file():
        if storage.backend != row[11]:
            raise SourceValidationError("Configured storage backend does not match this source")
        try:
            storage.download_file(
                row[12],
                stored_path,
                expected_sha256=row[1],
                expected_size=row[4],
            )
        except StorageError as exc:
            raise SourceValidationError("Stored source could not be recovered") from exc
    return SourceAsset(
        row[0],
        row[1],
        row[2],
        stored_path,
        row[4],
        row[5],
        row[6],
        row[7],
        bool(row[8]),
        row[9],
        row[10],
        row[11],
        row[12],
        row[13],
    )


def probe_video(path: Path) -> dict[str, int | float]:
    """Read local video metadata with ffprobe using an argument vector, not a shell."""
    executable = shutil.which("ffprobe")
    if executable is None:
        raise SourceValidationError("ffprobe is required for video validation")
    command = [
        executable,
        "-v",
        "error",
        "-show_entries",
        "format=duration:stream=codec_type,width,height",
        "-of",
        "json",
        str(path),
    ]
    try:
        result = subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
            timeout=30,
        )
        payload = json.loads(result.stdout)
    except (subprocess.SubprocessError, json.JSONDecodeError) as exc:
        raise SourceValidationError("ffprobe could not read the video metadata") from exc
    video = next(
        (stream for stream in payload.get("streams", []) if stream.get("codec_type") == "video"),
        None,
    )
    has_audio = any(stream.get("codec_type") == "audio" for stream in payload.get("streams", []))
    try:
        duration = float(payload["format"]["duration"])
        width = int(video["width"])
        height = int(video["height"])
    except (KeyError, TypeError, ValueError) as exc:
        raise SourceValidationError("Video is missing duration or video stream metadata") from exc
    if width <= 0 or height <= 0:
        raise SourceValidationError("Video dimensions must be positive")
    return {
        "duration_seconds": duration,
        "width": width,
        "height": height,
        "has_audio": has_audio,
    }


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source_file:
        for chunk in iter(lambda: source_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
