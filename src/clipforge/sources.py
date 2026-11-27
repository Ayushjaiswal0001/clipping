"""Rights-aware ingestion of user-provided local media files."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from clipforge.db import Database
from clipforge.operations import check_quota, record_usage

AuthorizationStatus = Literal["PENDING", "AUTHORIZED", "BLOCKED"]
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
) -> SourceAsset:
    """Validate, hash, deduplicate and copy a local user-provided video.

    This accepts filesystem paths only; it never fetches URLs or external content.
    Processing may happen while rights are pending, but `publishing_ready` remains
    false until explicit evidence accompanies an authorized status.
    """
    if authorization_status not in {"PENDING", "AUTHORIZED", "BLOCKED"}:
        raise SourceValidationError("Unsupported authorization status")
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
            "width, height, has_audio, authorization_status, authorization_evidence "
            "FROM ingested_sources WHERE sha256 = ?",
            (digest,),
        ).fetchone()
        if existing is not None:
            return SourceAsset(
                existing[0],
                digest,
                existing[1],
                Path(existing[2]),
                existing[3],
                existing[4],
                existing[5],
                existing[6],
                bool(existing[7]),
                existing[8],
                existing[9],
            )

        check_quota(database, "source_duration_seconds", float(metadata["duration_seconds"]))
        check_quota(database, "storage_bytes_added", float(size))
        source_id = str(uuid.uuid4())
        destination_dir = Path(storage_root).expanduser().resolve() / "sources"
        destination_dir.mkdir(parents=True, exist_ok=True)
        destination = destination_dir / f"{source_id}{path.suffix.lower()}"
        temporary = destination.with_suffix(destination.suffix + ".partial")
        shutil.copyfile(path, temporary)
        if _sha256(temporary) != digest:
            temporary.unlink(missing_ok=True)
            raise SourceValidationError("Copied media failed its checksum verification")
        temporary.replace(destination)
        try:
            connection.execute(
                "INSERT INTO ingested_sources (id, sha256, original_name, storage_path, "
                "media_type, file_size_bytes, duration_seconds, width, height, "
                "has_audio, authorization_status, authorization_evidence) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    source_id,
                    digest,
                    path.name,
                    str(destination),
                    "video",
                    size,
                    metadata["duration_seconds"],
                    metadata["width"],
                    metadata["height"],
                    int(metadata["has_audio"]),
                    authorization_status,
                    evidence,
                ),
            )
            connection.commit()
        except Exception:
            connection.rollback()
            destination.unlink(missing_ok=True)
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


def get_source(database: Database, source_id: str) -> SourceAsset:
    connection = database.connect()
    try:
        row = connection.execute(
            "SELECT id, sha256, original_name, storage_path, file_size_bytes, "
            "duration_seconds, width, height, has_audio, authorization_status, "
            "authorization_evidence "
            "FROM ingested_sources WHERE id = ?",
            (source_id,),
        ).fetchone()
    finally:
        connection.close()
    if row is None:
        raise SourceValidationError("Source was not found")
    return SourceAsset(
        row[0],
        row[1],
        row[2],
        Path(row[3]),
        row[4],
        row[5],
        row[6],
        row[7],
        bool(row[8]),
        row[9],
        row[10],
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
