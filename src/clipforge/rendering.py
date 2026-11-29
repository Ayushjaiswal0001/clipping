"""Validated, subtitle-burned vertical MP4 rendering through FFmpeg."""

from __future__ import annotations

import hashlib
import json
import logging
import re
import shutil
import subprocess
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path, PurePosixPath

from clipforge.db import Database
from clipforge.operations import acquire_job_lock, check_quota, record_usage, release_job_lock
from clipforge.sources import get_source
from clipforge.storage import LocalFilesystemStorage, MediaStorage, StorageError
from clipforge.transcription import TranscriptSegment, load_transcript

logger = logging.getLogger(__name__)


class RenderError(RuntimeError):
    """Raised when a render fails encoding or quality validation."""


@dataclass(frozen=True, slots=True)
class RenderValidation:
    valid: bool
    errors: tuple[str, ...]
    duration_seconds: float
    width: int
    height: int
    video_codec: str
    audio_codec: str
    frame_rate: float
    mean_volume_db: float | None
    black_frame_seconds: float


@dataclass(frozen=True, slots=True)
class RenderedAsset:
    asset_id: str
    job_id: str
    candidate_id: str
    output_path: Path
    thumbnail_path: Path
    sha256: str
    file_size_bytes: int
    validation: RenderValidation
    publishing_ready: bool


def render_candidate(
    database: Database,
    candidate_id: str,
    *,
    output_root: Path,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    maximum_duration_seconds: float = 60,
    minimum_duration_seconds: float = 0,
    crf: int = 22,
    storage: MediaStorage | None = None,
    storage_root: Path | None = None,
) -> RenderedAsset:
    owner_id = str(uuid.uuid4())
    lock_key = f"render-candidate:{candidate_id}"
    if not acquire_job_lock(
        database, lock_key=lock_key, owner_id=owner_id, lease=timedelta(hours=2)
    ):
        raise RenderError("Candidate is already being rendered")
    try:
        return _render_candidate_unlocked(
            database,
            candidate_id,
            output_root=output_root,
            width=width,
            height=height,
            fps=fps,
            maximum_duration_seconds=maximum_duration_seconds,
            minimum_duration_seconds=minimum_duration_seconds,
            crf=crf,
            storage=storage,
            storage_root=storage_root,
        )
    finally:
        release_job_lock(database, lock_key=lock_key, owner_id=owner_id)


def _render_candidate_unlocked(
    database: Database,
    candidate_id: str,
    *,
    output_root: Path,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
    maximum_duration_seconds: float = 60,
    minimum_duration_seconds: float = 0,
    crf: int = 22,
    storage: MediaStorage | None = None,
    storage_root: Path | None = None,
) -> RenderedAsset:
    """Render one reviewed candidate; no publishing or network request is made."""
    if width <= 0 or height <= 0 or fps <= 0:
        raise ValueError("Output width, height and frame rate must be positive")
    if height / width != 16 / 9:
        raise ValueError("Output dimensions must use a 9:16 portrait aspect ratio")
    executable = shutil.which("ffmpeg")
    if executable is None:
        raise RenderError("ffmpeg is required for rendering")
    connection = database.connect()
    try:
        row = connection.execute(
            "SELECT id, source_id, start_seconds, end_seconds, transcript_text, "
            "quality_status FROM clip_candidates WHERE id = ?",
            (candidate_id,),
        ).fetchone()
        if row is None:
            raise RenderError("Clip candidate was not found")
        if row[5] != "READY":
            raise RenderError("Candidate must pass quality review before rendering")
        review = connection.execute(
            "SELECT status FROM approvals WHERE entity_type = 'clip_candidate' "
            "AND entity_id = ? AND action = 'EDITORIAL_REVIEW' "
            "ORDER BY resolved_at DESC, requested_at DESC LIMIT 1",
            (candidate_id,),
        ).fetchone()
        if review is None or review[0] != "APPROVED":
            raise RenderError("Candidate requires an explicit editorial approval before rendering")
        prior = connection.execute(
            "SELECT id, output_path FROM render_jobs WHERE candidate_id = ?",
            (candidate_id,),
        ).fetchone()
        if prior is not None:
            existing = connection.execute(
                "SELECT id, sha256, file_size_bytes, width, height, duration_seconds, "
                "video_codec, audio_codec, frame_rate, subtitle_burned_in, "
                "storage_backend, storage_key "
                "FROM rendered_assets WHERE render_job_id = ?",
                (prior[0],),
            ).fetchone()
            output_path = (
                Path(prior[1]).expanduser()
                if prior[1]
                else Path(output_root).expanduser() / f"{candidate_id}.mp4"
            )
            if not output_path.is_absolute():
                base_root = storage_root or Path(output_root).expanduser().parent
                output_path = Path(base_root) / output_path
            intact = (
                existing is not None
                and output_path.is_file()
                and output_path.stat().st_size == int(existing[2])
                and _sha256(output_path) == existing[1]
            )
            if existing and not intact and storage is not None and existing[11]:
                if storage.backend != existing[10]:
                    raise RenderError("Configured storage backend does not match this render")
                try:
                    output_path.unlink(missing_ok=True)
                    storage.download_file(
                        existing[11],
                        output_path,
                        expected_sha256=existing[1],
                        expected_size=existing[2],
                    )
                except StorageError as exc:
                    logger.warning("Stored render could not be recovered: %s", type(exc).__name__)
            intact = (
                existing is not None
                and output_path.is_file()
                and output_path.stat().st_size == int(existing[2])
                and _sha256(output_path) == existing[1]
            )
            if existing and intact:
                thumbnail = output_path.with_suffix(".jpg")
                validation = validate_render(
                    output_path,
                    expected_width=width,
                    expected_height=height,
                    expected_fps=fps,
                    maximum_duration=maximum_duration_seconds,
                )
                if validation.valid:
                    return RenderedAsset(
                        existing[0],
                        prior[0],
                        candidate_id,
                        output_path,
                        thumbnail,
                        existing[1],
                        existing[2],
                        validation,
                        get_source(
                            database,
                            row[1],
                            storage=storage,
                            storage_root=storage_root,
                        ).publishing_ready,
                    )
            job_id = prior[0]
            connection.execute(
                "UPDATE render_jobs SET status = 'RUNNING', error_code = NULL, "
                "error_summary = NULL, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (job_id,),
            )
        else:
            job_id = str(uuid.uuid4())
            connection.execute(
                "INSERT INTO render_jobs (id, candidate_id, status) VALUES (?, ?, 'RUNNING')",
                (job_id, candidate_id),
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

    source = get_source(
        database,
        row[1],
        storage=storage,
        storage_root=storage_root,
    )
    if source.authorization_status == "BLOCKED":
        _finish_render_job(database, job_id, "ACTION_REQUIRED", "RIGHTS_BLOCKED")
        raise RenderError("Rendering is blocked because source rights are blocked")
    duration = float(row[3] - row[2])
    if duration < minimum_duration_seconds or duration > maximum_duration_seconds:
        _finish_render_job(database, job_id, "FAILED", "DURATION_OUT_OF_RANGE")
        raise RenderError("Candidate duration falls outside configured render limits")
    if not source.has_audio:
        _finish_render_job(database, job_id, "FAILED", "AUDIO_MISSING")
        raise RenderError("Candidate source has no audio track")
    estimated_storage = int(duration * 5_000_000)
    check_quota(database, "render_duration_seconds", duration)
    check_quota(database, "storage_bytes_added", estimated_storage)
    transcript = load_transcript(database, source.source_id)
    srt_text = _build_srt(transcript.segments, float(row[2]), float(row[3]))
    if not srt_text.strip():
        _finish_render_job(database, job_id, "FAILED", "SUBTITLES_MISSING")
        raise RenderError("Candidate has no timed subtitles")

    destination_root = Path(output_root).expanduser().resolve()
    destination_root.mkdir(parents=True, exist_ok=True)
    output_path = destination_root / f"{candidate_id}.mp4"
    partial_path = destination_root / f"{candidate_id}.partial.mp4"
    subtitle_path = destination_root / f"{candidate_id}.srt"
    thumbnail_path = destination_root / f"{candidate_id}.jpg"
    sidecar_path = destination_root / f"{candidate_id}.json"
    subtitle_path.write_text(srt_text, encoding="utf-8")
    subtitle_filter = (
        f"subtitles='{_escape_filter_path(subtitle_path)}':"
        "force_style='FontName=Arial,FontSize=10,Outline=2,Shadow=1,MarginV=36'"
    )
    video_filter = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height}:(iw-ow)/2:(ih-oh)/2,fps={fps},"
        f"format=yuv420p,{subtitle_filter}"
    )
    command = [
        executable,
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        # Reset the filtered clip timeline to zero so its SRT cue times align.
        "-ss",
        str(row[2]),
        "-i",
        str(source.storage_path),
        "-t",
        str(duration),
        "-vf",
        video_filter,
        "-af",
        "loudnorm=I=-16:LRA=11:TP=-1.5",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        str(crf),
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-r",
        str(fps),
        "-movflags",
        "+faststart",
        str(partial_path),
    ]
    try:
        result = subprocess.run(command, check=False, capture_output=True, text=True, timeout=1800)
        if result.returncode != 0:
            raise RenderError("FFmpeg render failed; inspect the local FFmpeg error output")
        validation = validate_render(
            partial_path,
            expected_width=width,
            expected_height=height,
            expected_fps=fps,
            minimum_duration=minimum_duration_seconds,
            maximum_duration=maximum_duration_seconds,
        )
        if not validation.valid:
            raise RenderError("Rendered MP4 failed validation: " + "; ".join(validation.errors))
        actual_size = partial_path.stat().st_size
        check_quota(database, "storage_bytes_added", actual_size)
        partial_path.replace(output_path)
        _make_thumbnail(executable, output_path, thumbnail_path)
        digest = _sha256(output_path)
        size = output_path.stat().st_size
        sidecar_path.write_text(
            json.dumps(
                {
                    "candidate_id": candidate_id,
                    "source_id": source.source_id,
                    "start_seconds": row[2],
                    "end_seconds": row[3],
                    "preset": "general",
                    "render_validation": validation.__dict__
                    if hasattr(validation, "__dict__")
                    else {
                        "valid": validation.valid,
                        "errors": list(validation.errors),
                        "duration_seconds": validation.duration_seconds,
                    },
                    "rights_status": source.authorization_status,
                    "publishing_ready": source.publishing_ready,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        storage_key = f"renders/{candidate_id}/{digest}.mp4" if storage is not None else None
        storage_backend = storage.backend if storage is not None else "local"
        storage_path = str(output_path)
        if storage is not None and storage_key is not None:
            try:
                stored = storage.put_file(
                    output_path,
                    storage_key,
                    content_type="video/mp4",
                    metadata={"candidate-id": candidate_id, "sha256": digest},
                )
            except StorageError as exc:
                raise RenderError("Rendered media could not be stored and verified") from exc
            if stored.sha256 != digest or stored.size_bytes != size:
                raise RenderError("Stored rendered media failed integrity verification")
            if isinstance(storage, LocalFilesystemStorage):
                storage_path = str(storage.path_for_key(storage_key))
            else:
                storage_path = str(PurePosixPath(storage_key))
        _store_rendered_asset(
            database,
            job_id=job_id,
            candidate_id=candidate_id,
            output_path=output_path,
            digest=digest,
            size=size,
            validation=validation,
            storage_path=storage_path,
            storage_backend=storage_backend,
            storage_key=storage_key,
        )
        record_usage(
            database,
            quota_key="render_duration_seconds",
            quantity=duration,
            unit="seconds",
            idempotency_key=f"render-duration:{candidate_id}",
            entity_id=candidate_id,
            evidence=f"Validated render job {job_id}",
        )
        record_usage(
            database,
            quota_key="storage_bytes_added",
            quantity=float(size),
            unit="bytes",
            idempotency_key=f"render-storage:{digest}",
            entity_id=candidate_id,
            evidence=f"Validated rendered asset sha256={digest}",
        )
        stored = database.connect()
        try:
            asset_id = stored.execute(
                "SELECT id FROM rendered_assets WHERE render_job_id = ?", (job_id,)
            ).fetchone()[0]
        finally:
            stored.close()
        return RenderedAsset(
            asset_id,
            job_id,
            candidate_id,
            output_path,
            thumbnail_path,
            digest,
            size,
            validation,
            source.publishing_ready,
        )
    except Exception as exc:
        partial_path.unlink(missing_ok=True)
        _finish_render_job(database, job_id, "FAILED", type(exc).__name__)
        raise
    finally:
        subtitle_path.unlink(missing_ok=True)


def validate_render(
    path: Path,
    *,
    expected_width: int = 1080,
    expected_height: int = 1920,
    expected_fps: float = 30,
    minimum_duration: float = 0,
    maximum_duration: float = 60,
) -> RenderValidation:
    """Inspect codecs, geometry, duration, frame rate, black frames and audio level."""
    probe = shutil.which("ffprobe")
    ffmpeg = shutil.which("ffmpeg")
    if probe is None or ffmpeg is None:
        raise RenderError("ffprobe and ffmpeg are required for render validation")
    if not path.is_file() or path.stat().st_size == 0:
        return RenderValidation(
            False, ("Output file is missing or empty",), 0, 0, 0, "", "", 0, None, 0
        )
    command = [
        probe,
        "-v",
        "error",
        "-show_entries",
        "format=duration:stream=codec_type,codec_name,width,height,r_frame_rate,duration",
        "-of",
        "json",
        str(path),
    ]
    try:
        payload = json.loads(
            subprocess.run(command, check=True, capture_output=True, text=True, timeout=30).stdout
        )
    except (subprocess.SubprocessError, json.JSONDecodeError):
        return RenderValidation(
            False, ("ffprobe could not decode the output",), 0, 0, 0, "", "", 0, None, 0
        )
    video = next(
        (item for item in payload.get("streams", []) if item.get("codec_type") == "video"),
        {},
    )
    audio = next(
        (item for item in payload.get("streams", []) if item.get("codec_type") == "audio"),
        {},
    )
    duration = float(payload.get("format", {}).get("duration") or 0)
    width = int(video.get("width") or 0)
    height = int(video.get("height") or 0)
    video_codec = str(video.get("codec_name") or "")
    audio_codec = str(audio.get("codec_name") or "")
    frame_rate = _parse_rate(str(video.get("r_frame_rate") or "0/1"))
    analysis = subprocess.run(
        [
            ffmpeg,
            "-nostdin",
            "-hide_banner",
            "-i",
            str(path),
            "-vf",
            "blackdetect=d=0.1:pix_th=0.10",
            "-af",
            "volumedetect",
            "-f",
            "null",
            "-",
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=300,
    )
    diagnostics = analysis.stderr
    black_seconds = sum(
        max(0.0, float(end) - float(start))
        for start, end in re.findall(r"black_start:([0-9.]+)\s+black_end:([0-9.]+)", diagnostics)
    )
    volume_match = re.search(r"mean_volume:\s*(-?[0-9.]+)\s*dB", diagnostics)
    mean_volume = float(volume_match.group(1)) if volume_match else None
    errors: list[str] = []
    if analysis.returncode != 0:
        errors.append("FFmpeg could not decode the output for quality analysis")
    if (width, height) != (expected_width, expected_height):
        errors.append("Unexpected output resolution")
    if not height or abs(width / height - 9 / 16) > 0.001:
        errors.append("Output aspect ratio is not 9:16")
    if video_codec != "h264":
        errors.append("Video codec is not H.264")
    if audio_codec != "aac":
        errors.append("Audio codec is not AAC")
    if abs(frame_rate - expected_fps) > 0.05:
        errors.append("Frame rate does not match the configured target")
    if not minimum_duration <= duration <= maximum_duration:
        errors.append("Output duration falls outside configured limits")
    if abs(float(audio.get("duration") or duration) - duration) > 0.25:
        errors.append("Audio/video duration difference exceeds 250 ms")
    if mean_volume is None or mean_volume <= -60:
        errors.append("Output audio is silent or could not be measured")
    if black_seconds > 1.0:
        errors.append("Output contains more than one second of detected black video")
    return RenderValidation(
        not errors,
        tuple(errors),
        duration,
        width,
        height,
        video_codec,
        audio_codec,
        frame_rate,
        mean_volume,
        black_seconds,
    )


def _build_srt(segments: tuple[TranscriptSegment, ...], clip_start: float, clip_end: float) -> str:
    cues: list[str] = []
    index = 1
    for segment in segments:
        if segment.end <= clip_start or segment.start >= clip_end:
            continue
        words = [word for word in segment.words if word.end > clip_start and word.start < clip_end]
        if not words:
            text = segment.text.strip()
            if text:
                start = max(segment.start, clip_start) - clip_start
                end = min(segment.end, clip_end) - clip_start
                cues.append(f"{index}\n{_srt_time(start)} --> {_srt_time(end)}\n{text}\n")
                index += 1
            continue
        for offset in range(0, len(words), 7):
            chunk = words[offset : offset + 7]
            text = _wrap_words("".join(word.text for word in chunk), max_chars=28)
            start = max(chunk[0].start, clip_start) - clip_start
            end = min(chunk[-1].end, clip_end) - clip_start
            if text and end > start:
                cues.append(f"{index}\n{_srt_time(start)} --> {_srt_time(end)}\n{text}\n")
                index += 1
    return "\n".join(cues)


def _wrap_words(text: str, *, max_chars: int) -> str:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        if current and len(current) + len(word) + 1 > max_chars:
            lines.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    if current:
        lines.append(current)
    if len(lines) > 2:
        return (
            " ".join(words[: max(1, len(words) // 2)])
            + "\n"
            + " ".join(words[max(1, len(words) // 2) :])
        )
    return "\n".join(lines)


def _srt_time(seconds: float) -> str:
    milliseconds = round(max(0, seconds) * 1000)
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    whole_seconds, millis = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{whole_seconds:02},{millis:03}"


def _escape_filter_path(path: Path) -> str:
    return str(path.resolve()).replace("\\", "/").replace(":", r"\:").replace("'", r"\'")


def _parse_rate(value: str) -> float:
    try:
        numerator, denominator = value.split("/", 1)
        return float(numerator) / float(denominator)
    except (ValueError, ZeroDivisionError):
        return 0.0


def _make_thumbnail(ffmpeg: str, video: Path, thumbnail: Path) -> None:
    result = subprocess.run(
        [
            ffmpeg,
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-ss",
            "1",
            "-i",
            str(video),
            "-frames:v",
            "1",
            "-q:v",
            "2",
            str(thumbnail),
        ],
        check=False,
        capture_output=True,
        timeout=120,
    )
    if result.returncode != 0 or not thumbnail.is_file():
        raise RenderError("FFmpeg could not create the output thumbnail")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source_file:
        for chunk in iter(lambda: source_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _store_rendered_asset(
    database: Database,
    *,
    job_id: str,
    candidate_id: str,
    output_path: Path,
    digest: str,
    size: int,
    validation: RenderValidation,
    storage_path: str,
    storage_backend: str,
    storage_key: str | None,
) -> None:
    connection = database.connect()
    try:
        connection.execute(
            "INSERT INTO rendered_assets (id, render_job_id, storage_path, sha256, "
            "file_size_bytes, width, height, duration_seconds, video_codec, audio_codec, "
            "frame_rate, subtitle_burned_in, validated_at, storage_backend, storage_key) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?) "
            "ON CONFLICT(render_job_id) DO UPDATE SET id = excluded.id, "
            "storage_path = excluded.storage_path, sha256 = excluded.sha256, "
            "file_size_bytes = excluded.file_size_bytes, width = excluded.width, "
            "height = excluded.height, duration_seconds = excluded.duration_seconds, "
            "video_codec = excluded.video_codec, audio_codec = excluded.audio_codec, "
            "frame_rate = excluded.frame_rate, subtitle_burned_in = 1, "
            "validated_at = excluded.validated_at, storage_backend = excluded.storage_backend, "
            "storage_key = excluded.storage_key",
            (
                str(uuid.uuid4()),
                job_id,
                storage_path,
                digest,
                size,
                validation.width,
                validation.height,
                validation.duration_seconds,
                validation.video_codec,
                validation.audio_codec,
                validation.frame_rate,
                datetime.now(UTC).isoformat(timespec="seconds"),
                storage_backend,
                storage_key,
            ),
        )
        connection.execute(
            "UPDATE render_jobs SET status = 'SUCCEEDED', output_path = ?, "
            "updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (storage_path, job_id),
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def _finish_render_job(database: Database, job_id: str, status: str, code: str) -> None:
    connection = database.connect()
    try:
        connection.execute(
            "UPDATE render_jobs SET status = ?, error_code = ?, "
            "error_summary = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (status, code, code.replace("_", " ").lower(), job_id),
        )
        connection.commit()
    finally:
        connection.close()
