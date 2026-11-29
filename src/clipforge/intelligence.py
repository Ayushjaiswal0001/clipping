"""Explainable scene, silence, transcript-window and clip quality analysis."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import uuid
from dataclasses import dataclass
from pathlib import Path

from clipforge.db import Database
from clipforge.sources import SourceValidationError, get_source
from clipforge.storage import MediaStorage
from clipforge.transcription import TranscriptSegment, load_transcript

_TIMESTAMP = re.compile(r"pts_time:([0-9]+(?:\.[0-9]+)?)")
_SILENCE_START = re.compile(r"silence_start: ([0-9]+(?:\.[0-9]+)?)")
_SILENCE_END = re.compile(r"silence_end: ([0-9]+(?:\.[0-9]+)?)")
_CURIOSITY = {"why", "how", "secret", "truth", "mistake", "surprise", "imagine"}
_EMOTION = {"love", "hate", "fear", "amazing", "shocking", "incredible", "beautiful"}
_HOOKS = {"stop", "watch", "imagine", "listen", "never", "here's", "why", "how"}


@dataclass(frozen=True, slots=True)
class SilenceInterval:
    start: float
    end: float


@dataclass(frozen=True, slots=True)
class ClipCandidate:
    candidate_id: str
    source_id: str
    start_seconds: float
    end_seconds: float
    transcript_text: str
    score: float | None
    score_components: dict[str, object]
    quality_status: str
    rejection_reasons: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class TopicSegment:
    start_seconds: float
    end_seconds: float
    text: str
    keywords: tuple[str, ...]
    similarity_confidence: float
    method: str = "lexical-overlap-heuristic"


def detect_scenes(
    database: Database,
    source_id: str,
    *,
    threshold: float = 0.35,
    storage: MediaStorage | None = None,
    storage_root: Path | None = None,
) -> list[tuple[float, float]]:
    """Detect visual changes with FFmpeg's scene filter and persist scene intervals."""
    if not 0 < threshold < 1:
        raise ValueError("threshold must be between 0 and 1")
    source = get_source(
        database,
        source_id,
        storage=storage,
        storage_root=storage_root,
    )
    method = f"ffmpeg-scene-{threshold:.2f}"
    connection = database.connect()
    try:
        cached = connection.execute(
            "SELECT start_seconds, end_seconds FROM scenes "
            "WHERE source_id = ? AND detection_method = ? ORDER BY start_seconds",
            (source_id, method),
        ).fetchall()
    finally:
        connection.close()
    if cached:
        return [(float(row[0]), float(row[1])) for row in cached]
    executable = shutil.which("ffmpeg")
    if executable is None:
        raise SourceValidationError("ffmpeg is required for scene detection")
    command = [
        executable,
        "-nostdin",
        "-hide_banner",
        "-i",
        str(source.storage_path),
        "-vf",
        f"select='gt(scene,{threshold})',showinfo",
        "-an",
        "-f",
        "null",
        "-",
    ]
    try:
        result = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            timeout=max(120, int(source.duration_seconds * 3)),
        )
    except subprocess.SubprocessError as exc:
        raise SourceValidationError("FFmpeg scene detection failed") from exc
    if result.returncode != 0:
        raise SourceValidationError("FFmpeg scene detection failed")
    cuts = sorted(
        {
            float(match.group(1))
            for match in _TIMESTAMP.finditer(result.stderr)
            if 0 < float(match.group(1)) < source.duration_seconds
        }
    )
    bounds = [0.0, *cuts, source.duration_seconds]
    intervals = [
        (round(start, 3), round(end, 3)) for start, end in zip(bounds, bounds[1:], strict=False)
    ]
    connection = database.connect()
    try:
        connection.execute(
            "DELETE FROM scenes WHERE source_id = ? AND detection_method = ?",
            (source_id, method),
        )
        connection.executemany(
            "INSERT INTO scenes (id, source_id, start_seconds, end_seconds, "
            "detection_method, confidence) VALUES (?, ?, ?, ?, ?, ?)",
            [
                (
                    str(uuid.uuid4()),
                    source_id,
                    start,
                    end,
                    method,
                    0.5,
                )
                for start, end in intervals
            ],
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return intervals


def detect_silences(
    source_path: Path,
    *,
    threshold_db: float = -35,
    minimum_duration: float = 0.5,
) -> list[SilenceInterval]:
    """Return silence ranges measured by FFmpeg's silencedetect filter."""
    executable = shutil.which("ffmpeg")
    if executable is None:
        raise SourceValidationError("ffmpeg is required for silence detection")
    command = [
        executable,
        "-nostdin",
        "-hide_banner",
        "-i",
        str(source_path),
        "-af",
        f"silencedetect=noise={threshold_db}dB:d={minimum_duration}",
        "-f",
        "null",
        "-",
    ]
    try:
        result = subprocess.run(command, check=False, capture_output=True, text=True, timeout=300)
    except subprocess.SubprocessError as exc:
        raise SourceValidationError("FFmpeg silence detection failed") from exc
    if result.returncode != 0:
        raise SourceValidationError("FFmpeg silence detection failed")
    open_start: float | None = None
    intervals: list[SilenceInterval] = []
    for line in result.stderr.splitlines():
        start_match = _SILENCE_START.search(line)
        end_match = _SILENCE_END.search(line)
        if start_match:
            open_start = float(start_match.group(1))
        elif end_match and open_start is not None:
            end = float(end_match.group(1))
            if end > open_start:
                intervals.append(SilenceInterval(open_start, end))
            open_start = None
    return intervals


def detect_topic_segments(
    segments: tuple[TranscriptSegment, ...],
    *,
    minimum_topic_seconds: float = 45,
    maximum_topic_seconds: float = 180,
    overlap_threshold: float = 0.08,
) -> list[TopicSegment]:
    """Group timestamped transcript text by lexical overlap and duration.

    This inexpensive heuristic does not claim semantic understanding. Confidence
    reports measured token overlap between adjacent transcript segments.
    """
    if minimum_topic_seconds <= 0 or maximum_topic_seconds <= minimum_topic_seconds:
        raise ValueError("Topic durations must satisfy 0 < minimum < maximum")
    if not 0 <= overlap_threshold <= 1:
        raise ValueError("overlap_threshold must be between 0 and 1")
    groups: list[list[TranscriptSegment]] = []
    current: list[TranscriptSegment] = []
    current_terms: set[str] = set()
    for segment in segments:
        if not segment.text.strip() or segment.end <= segment.start:
            continue
        terms = _topic_terms(segment.text)
        elapsed = segment.end - current[0].start if current else 0
        overlap = (
            len(current_terms & terms) / len(current_terms | terms)
            if current_terms | terms
            else 1.0
        )
        should_break = (
            bool(current)
            and elapsed >= minimum_topic_seconds
            and (
                overlap < overlap_threshold
                or segment.end - current[0].start > maximum_topic_seconds
            )
        )
        if should_break:
            groups.append(current)
            current = []
            current_terms = set()
        if current and segment.start - current[-1].end >= 8:
            groups.append(current)
            current = []
            current_terms = set()
        current.append(segment)
        current_terms.update(terms)
    if current:
        groups.append(current)
    results = []
    for group in groups:
        text = " ".join(item.text.strip() for item in group)
        pairwise = []
        for previous, following in zip(group, group[1:], strict=False):
            left = _topic_terms(previous.text)
            right = _topic_terms(following.text)
            union = left | right
            pairwise.append(len(left & right) / len(union) if union else 1.0)
        confidence = sum(pairwise) / len(pairwise) if pairwise else 0.0
        results.append(
            TopicSegment(
                group[0].start,
                group[-1].end,
                text,
                tuple(sorted(_topic_terms(text))),
                round(confidence, 3),
            )
        )
    return results


def generate_clip_candidates(
    database: Database,
    source_id: str,
    *,
    minimum_duration: float = 15,
    maximum_duration: float = 60,
    preset_name: str = "general",
    speaker_segmentation: str | None = None,
    storage: MediaStorage | None = None,
    storage_root: Path | None = None,
) -> list[ClipCandidate]:
    """Build sentence-aligned transcript windows and score observed features.

    Transcript segment timestamps are used as received from the ASR model. This
    performs no semantic rewriting; lexical scores are heuristics and carry notes.
    """
    if minimum_duration <= 0 or maximum_duration <= minimum_duration:
        raise ValueError("Clip durations must satisfy 0 < minimum < maximum")
    source = get_source(
        database,
        source_id,
        storage=storage,
        storage_root=storage_root,
    )
    transcript = load_transcript(database, source_id)
    if transcript.status != "COMPLETE" or not transcript.segments:
        raise ValueError("A complete non-empty transcript is required")
    groups = _group_segments(
        transcript.segments,
        minimum_duration=minimum_duration,
        maximum_duration=maximum_duration,
        scene_cuts=_load_scene_cuts(database, source_id),
    )
    candidates: list[ClipCandidate] = []
    connection = database.connect()
    try:
        existing_texts = [
            row[0]
            for row in connection.execute(
                "SELECT transcript_text FROM clip_candidates WHERE source_id = ?",
                (source_id,),
            )
        ]
        for group in groups:
            start = group[0].start
            end = group[-1].end
            text = " ".join(segment.text.strip() for segment in group).strip()
            components = score_transcript_candidate(
                text,
                duration=end - start,
                width=source.width,
                height=source.height,
                has_audio=True,
                speaker_segmentation=speaker_segmentation,
            )
            score = _weighted_score(components)
            reasons: list[str] = []
            if not _ends_complete_sentence(text):
                reasons.append("Transcript window may end mid-thought")
            if end - start > maximum_duration:
                reasons.append("Candidate exceeds preset duration maximum")
            duplicate_of = _near_duplicate(text, existing_texts)
            if duplicate_of:
                reasons.append("Near-duplicate transcript window already exists")
            quality = (
                "REJECTED"
                if reasons
                else "READY"
                if score is not None and score >= 60
                else "NEEDS_REVIEW"
            )
            candidate_id = str(uuid.uuid4())
            connection.execute(
                "INSERT OR IGNORE INTO clip_candidates (id, source_id, start_seconds, "
                "end_seconds, transcript_text, score, score_components_json, quality_status, "
                "rejection_reasons_json, preset_name) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    candidate_id,
                    source_id,
                    start,
                    end,
                    text,
                    score,
                    json.dumps(components),
                    quality,
                    json.dumps(reasons),
                    preset_name,
                ),
            )
            row = connection.execute(
                "SELECT id, score, quality_status, rejection_reasons_json "
                "FROM clip_candidates WHERE source_id = ? AND start_seconds = ? "
                "AND end_seconds = ?",
                (source_id, start, end),
            ).fetchone()
            candidates.append(
                ClipCandidate(
                    row[0],
                    source_id,
                    start,
                    end,
                    text,
                    row[1],
                    components,
                    row[2],
                    tuple(json.loads(row[3])),
                )
            )
            existing_texts.append(text)
        connection.commit()
        return sorted(candidates, key=lambda item: (item.score is None, -(item.score or 0)))
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def score_transcript_candidate(
    text: str,
    *,
    duration: float,
    width: int,
    height: int,
    has_audio: bool,
    speaker_segmentation: str | None = None,
) -> dict[str, object]:
    """Score measurable lexical/context/technical signals with documented heuristics."""
    words = re.findall(r"[\w']+", text.lower())
    if not words:
        return {"status": "UNKNOWN", "missing": ["transcript_text"]}
    unique_ratio = len(set(words)) / len(words)
    curiosity_hits = sum(word in _CURIOSITY for word in words)
    emotional_hits = sum(word in _EMOTION for word in words)
    opening = words[:8]
    sentence_complete = _ends_complete_sentence(text)
    starts_cleanly = bool(text[:1].isalpha() and text[:1].isupper())
    technical = min(100, 40 + int(min(width, height) / 12))
    if not has_audio:
        technical = min(technical, 35)
    if duration <= 0:
        technical = 0
    return {
        "hook_strength": min(
            100,
            45 + 35 * int(any(word in _HOOKS for word in opening)) + int(curiosity_hits > 0) * 20,
        ),
        "content_interest": min(
            100,
            35 + int(unique_ratio * 45) + min(20, sum(word.isdigit() for word in words) * 10),
        ),
        "context_completeness": 100 if starts_cleanly and sentence_complete else 40,
        "emotional_curiosity": min(100, 35 + curiosity_hits * 20 + emotional_hits * 15),
        "ending_quality": 90 if sentence_complete else 30,
        "technical_quality": technical,
        "heuristics": {
            "method": "transparent lexical and ffprobe metadata heuristic; no semantic model",
            "unique_token_ratio": round(unique_ratio, 3),
            "curiosity_terms": curiosity_hits,
            "emotional_terms": emotional_hits,
            "duration_seconds": round(duration, 3),
            "source_resolution": f"{width}x{height}",
            "speaker_segmentation": speaker_segmentation or "UNKNOWN",
        },
    }


def _group_segments(
    segments: tuple[TranscriptSegment, ...],
    *,
    minimum_duration: float,
    maximum_duration: float,
    scene_cuts: tuple[float, ...] = (),
) -> list[list[TranscriptSegment]]:
    groups: list[list[TranscriptSegment]] = []
    current: list[TranscriptSegment] = []
    start = 0.0
    for segment in segments:
        if not segment.text.strip() or segment.end <= segment.start:
            continue
        if current and (
            segment.start - current[-1].end > 2.5
            or segment.end - start > maximum_duration
            or any(current[-1].end <= cut <= segment.start for cut in scene_cuts)
        ):
            _append_group(groups, current, minimum_duration)
            current = []
        if not current:
            start = segment.start
        current.append(segment)
    if current:
        _append_group(groups, current, minimum_duration)
    return groups


def _load_scene_cuts(database: Database, source_id: str) -> tuple[float, ...]:
    connection = database.connect()
    try:
        rows = connection.execute(
            "SELECT end_seconds FROM scenes WHERE source_id = ? "
            "AND detection_method LIKE 'ffmpeg-scene-%' ORDER BY end_seconds",
            (source_id,),
        ).fetchall()
        return tuple(float(row[0]) for row in rows[:-1])
    finally:
        connection.close()


def _append_group(
    groups: list[list[TranscriptSegment]],
    current: list[TranscriptSegment],
    minimum_duration: float,
) -> None:
    if current[-1].end - current[0].start >= minimum_duration:
        groups.append(current.copy())


def _ends_complete_sentence(text: str) -> bool:
    return bool(text.rstrip().endswith((".", "!", "?", "…", ".”", "!”", "?”")))


def _weighted_score(components: dict[str, object]) -> float | None:
    keys = {
        "hook_strength": 0.25,
        "content_interest": 0.25,
        "context_completeness": 0.20,
        "emotional_curiosity": 0.15,
        "ending_quality": 0.10,
        "technical_quality": 0.05,
    }
    if any(not isinstance(components.get(key), int) for key in keys):
        return None
    return round(sum(float(components[key]) * weight for key, weight in keys.items()), 2)


def _near_duplicate(text: str, existing_texts: list[str], threshold: float = 0.8) -> bool:
    tokens = set(re.findall(r"[a-z0-9]+", text.lower()))
    if not tokens:
        return False
    for existing in existing_texts:
        other = set(re.findall(r"[a-z0-9]+", existing.lower()))
        union = tokens | other
        if union and len(tokens & other) / len(union) >= threshold:
            return True
    return False


def _topic_terms(text: str) -> set[str]:
    stopwords = {
        "about",
        "after",
        "again",
        "because",
        "been",
        "could",
        "from",
        "have",
        "into",
        "just",
        "more",
        "only",
        "over",
        "said",
        "some",
        "that",
        "their",
        "there",
        "these",
        "they",
        "this",
        "those",
        "very",
        "were",
        "what",
        "when",
        "where",
        "which",
        "while",
        "with",
        "would",
        "your",
    }
    return {
        token
        for token in re.findall(r"[a-z0-9]+", text.lower())
        if len(token) > 3 and token not in stopwords
    }
