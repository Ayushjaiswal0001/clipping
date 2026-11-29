"""CPU transcription through the optional open-source faster-whisper runtime."""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import uuid
from dataclasses import asdict, dataclass
from datetime import timedelta
from pathlib import Path
from typing import Any

from clipforge.db import Database
from clipforge.operations import acquire_job_lock, release_job_lock
from clipforge.sources import get_source
from clipforge.storage import MediaStorage


class TranscriptionError(RuntimeError):
    """Raised when audio extraction or local transcription fails."""


@dataclass(frozen=True, slots=True)
class WordTiming:
    start: float
    end: float
    text: str
    probability: float | None = None


@dataclass(frozen=True, slots=True)
class TranscriptSegment:
    start: float
    end: float
    text: str
    words: tuple[WordTiming, ...] = ()


@dataclass(frozen=True, slots=True)
class TranscriptionResult:
    transcript_id: str
    source_id: str
    model_name: str
    language: str | None
    status: str
    segments: tuple[TranscriptSegment, ...]


def extract_audio(source_path: Path, destination_path: Path) -> Path:
    """Extract mono 16 kHz PCM audio with FFmpeg for the local CPU model."""
    executable = shutil.which("ffmpeg")
    if executable is None:
        raise TranscriptionError("ffmpeg is required for audio extraction")
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        executable,
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(source_path),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-c:a",
        "pcm_s16le",
        str(destination_path),
    ]
    try:
        subprocess.run(command, check=True, capture_output=True, timeout=600)
    except subprocess.SubprocessError as exc:
        destination_path.unlink(missing_ok=True)
        raise TranscriptionError("FFmpeg audio extraction failed") from exc
    if not destination_path.is_file() or destination_path.stat().st_size == 0:
        raise TranscriptionError("FFmpeg produced an empty audio track")
    return destination_path


def transcribe_source(
    database: Database,
    source_id: str,
    *,
    model_name: str = "small",
    model_cache: Path | None = None,
    cpu_threads: int = 4,
    model_factory: Any | None = None,
    storage: MediaStorage | None = None,
    storage_root: Path | None = None,
    lock_owner_id: str | None = None,
    lock_lease: timedelta = timedelta(hours=24),
) -> TranscriptionResult:
    if not model_name.strip():
        raise ValueError("model_name is required")
    owner_id = lock_owner_id or str(uuid.uuid4())
    if not owner_id.strip():
        raise ValueError("lock_owner_id cannot be empty")
    lock_key = f"transcribe:{source_id}:{model_name}"
    if not acquire_job_lock(database, lock_key=lock_key, owner_id=owner_id, lease=lock_lease):
        raise TranscriptionError("Transcription is already in progress for this source and model")
    try:
        return _transcribe_source_unlocked(
            database,
            source_id,
            model_name=model_name,
            model_cache=model_cache,
            cpu_threads=cpu_threads,
            model_factory=model_factory,
            storage=storage,
            storage_root=storage_root,
        )
    finally:
        release_job_lock(database, lock_key=lock_key, owner_id=owner_id)


def _transcribe_source_unlocked(
    database: Database,
    source_id: str,
    *,
    model_name: str = "small",
    model_cache: Path | None = None,
    cpu_threads: int = 4,
    model_factory: Any | None = None,
    storage: MediaStorage | None = None,
    storage_root: Path | None = None,
) -> TranscriptionResult:
    """Transcribe a local ingested video; all inference runs on CPU in INT8 mode."""
    source = get_source(
        database,
        source_id,
        storage=storage,
        storage_root=storage_root,
    )
    if source.authorization_status == "BLOCKED":
        raise TranscriptionError("Rights are blocked for this source")
    if not source.storage_path.is_file():
        raise TranscriptionError("Stored source file is missing")
    if cpu_threads < 1 or cpu_threads > 64:
        raise ValueError("cpu_threads must be between 1 and 64")
    stored_model_name = f"faster-whisper:{model_name}:cpu-int8"
    connection = database.connect()
    try:
        cached = connection.execute(
            "SELECT id, source_id, model_name, language, status, segments_json "
            "FROM transcripts WHERE source_id = ? AND model_name = ?",
            (source_id, stored_model_name),
        ).fetchone()
    finally:
        connection.close()
    if cached is not None and cached[4] == "COMPLETE":
        segments = tuple(_parse_segment(item) for item in json.loads(cached[5]))
        return TranscriptionResult(cached[0], cached[1], cached[2], cached[3], cached[4], segments)
    if model_factory is None:
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise TranscriptionError(
                "Install the CPU transcription extra with `uv sync --extra processing --extra dev`"
            ) from exc
        model_factory = WhisperModel

    temp_directory = Path(tempfile.mkdtemp(prefix="clipforge-audio-"))
    audio_path = temp_directory / "source.wav"
    try:
        extract_audio(source.storage_path, audio_path)
        model_kwargs: dict[str, Any] = {
            "device": "cpu",
            "compute_type": "int8",
            "cpu_threads": cpu_threads,
        }
        if model_cache is not None:
            model_kwargs["download_root"] = str(model_cache)
        model = model_factory(model_name, **model_kwargs)
        generated, info = model.transcribe(
            str(audio_path),
            word_timestamps=True,
            vad_filter=True,
            beam_size=5,
        )
        segments = tuple(_normalize_segment(segment) for segment in generated)
        language = getattr(info, "language", None)
    finally:
        shutil.rmtree(temp_directory, ignore_errors=True)

    status = "COMPLETE" if segments else "PARTIAL"
    transcript_id = str(uuid.uuid4())
    connection = database.connect()
    try:
        connection.execute(
            "INSERT INTO transcripts (id, source_id, language, model_name, status, segments_json) "
            "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(source_id, model_name) DO UPDATE SET "
            "id = excluded.id, language = excluded.language, status = excluded.status, "
            "segments_json = excluded.segments_json, created_at = CURRENT_TIMESTAMP",
            (
                transcript_id,
                source_id,
                language,
                stored_model_name,
                status,
                json.dumps([_segment_payload(segment) for segment in segments]),
            ),
        )
        connection.commit()
        stored_id = connection.execute(
            "SELECT id FROM transcripts WHERE source_id = ? AND model_name = ?",
            (source_id, stored_model_name),
        ).fetchone()[0]
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return TranscriptionResult(
        stored_id,
        source_id,
        stored_model_name,
        language,
        status,
        segments,
    )


def load_transcript(database: Database, source_id: str) -> TranscriptionResult:
    connection = database.connect()
    try:
        row = connection.execute(
            "SELECT id, source_id, model_name, language, status, segments_json "
            "FROM transcripts WHERE source_id = ? ORDER BY created_at DESC LIMIT 1",
            (source_id,),
        ).fetchone()
    finally:
        connection.close()
    if row is None:
        raise TranscriptionError("No transcript is stored for this source")
    segments = tuple(_parse_segment(item) for item in json.loads(row[5]))
    prefix, _, model = row[2].partition(":")
    return TranscriptionResult(row[0], row[1], model, row[3], row[4], segments)


def _normalize_segment(segment: Any) -> TranscriptSegment:
    words = tuple(
        WordTiming(
            start=float(word.start),
            end=float(word.end),
            text=str(word.word),
            probability=(
                float(word.probability) if getattr(word, "probability", None) is not None else None
            ),
        )
        for word in (getattr(segment, "words", None) or ())
    )
    start = float(segment.start)
    end = float(segment.end)
    if start < 0 or end <= start:
        raise TranscriptionError("Model returned invalid segment timestamps")
    return TranscriptSegment(start, end, str(segment.text).strip(), words)


def _segment_payload(segment: TranscriptSegment) -> dict[str, Any]:
    return {
        "start": segment.start,
        "end": segment.end,
        "text": segment.text,
        "words": [asdict(word) for word in segment.words],
    }


def _parse_segment(payload: dict[str, Any]) -> TranscriptSegment:
    return TranscriptSegment(
        float(payload["start"]),
        float(payload["end"]),
        str(payload["text"]),
        tuple(WordTiming(**word) for word in payload.get("words", [])),
    )
