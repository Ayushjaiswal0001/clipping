import hashlib
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from clipforge.campaigns.base import AdapterResult, AdapterStatus, CampaignData
from clipforge.campaigns.discovery import _upsert_campaigns
from clipforge.cli import _campaign_rank, _parser, _terminal_safe_text, main
from clipforge.config import Settings
from clipforge.db import Database
from clipforge.intelligence import (
    detect_scenes,
    detect_silences,
    generate_clip_candidates,
    score_transcript_candidate,
)
from clipforge.operations import QuotaExceeded
from clipforge.rendering import RenderError, render_candidate, validate_render
from clipforge.sources import (
    SourceValidationError,
    authorize_source,
    get_source,
    ingest_local_video,
)
from clipforge.storage import StorageError, StoredObject
from clipforge.transcription import load_transcript, transcribe_source


class _MemoryObjectStorage:
    backend = "r2"

    def __init__(self):
        self.objects = {}

    def put_file(self, source, key, *, content_type=None, metadata=None):
        content = Path(source).read_bytes()
        digest = hashlib.sha256(content).hexdigest()
        existing = self.objects.get(key)
        if existing and existing["sha256"] != digest:
            raise StorageError("Refusing to replace a different test object")
        item = {
            "content": content,
            "sha256": digest,
            "content_type": content_type,
            "metadata": dict(metadata or {}),
        }
        self.objects[key] = item
        return StoredObject(key, len(content), digest, content_type, dict(metadata or {}))

    def download_file(self, key, destination, *, expected_sha256=None, expected_size=None):
        item = self.objects.get(key)
        if item is None:
            raise StorageError("Missing test object")
        content = item["content"]
        digest = hashlib.sha256(content).hexdigest()
        if expected_sha256 and digest != expected_sha256:
            raise StorageError("Test object checksum mismatch")
        if expected_size is not None and len(content) != expected_size:
            raise StorageError("Test object size mismatch")
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
        return StoredObject(
            key,
            len(content),
            digest,
            item["content_type"],
            item["metadata"],
        )

    def head(self, key):
        item = self.objects.get(key)
        if item is None:
            return None
        return StoredObject(
            key,
            len(item["content"]),
            item["sha256"],
            item["content_type"],
            item["metadata"],
        )

    def delete(self, key):
        self.objects.pop(key, None)


class TerminalOutputTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.campaign = CampaignData(
            external_campaign_id="12345678-1234-1234-1234-123456789abc",
            name="Safe\x1b[31mred\x07\r\n\u202e",
            url="https://contentrewards.com/c/campaigns/12345678-1234-1234-1234-123456789abc",
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_discovery_escapes_terminal_controls_in_campaign_name(self):
        settings = Settings(database_path=self.root / "state.db")
        result = AdapterResult(
            AdapterStatus.OK, value=[self.campaign], message="Read 1 campaign card."
        )
        output = StringIO()
        with (
            patch("clipforge.cli.Settings.from_env", return_value=settings),
            patch("clipforge.cli.configure_logging"),
            patch("clipforge.cli.Database"),
            patch("clipforge.cli.discover_and_store", return_value=(result, 0)),
            redirect_stdout(output),
        ):
            status = main(["discover", "--dry-run"])
        self.assertEqual(status, 0)
        rendered = output.getvalue()
        self.assertIn(r"Safe\x1b[31mred\x07\x0d\x0a\u202e", rendered)
        self.assertNotIn("\x1b", rendered)
        self.assertNotIn("\x07", rendered)
        self.assertNotIn("\r", rendered)
        self.assertNotIn("\u202e", rendered)

    def test_campaign_names_escape_characters_unsupported_by_terminal_encoding(self):
        with patch("clipforge.cli.sys.stdout", SimpleNamespace(encoding="cp1252")):
            rendered = _terminal_safe_text("Campaign � 🚀")
        self.assertTrue(rendered.isascii())
        rendered.encode("cp1252")

    def test_campaign_ranking_escapes_persisted_terminal_controls(self):
        database = Database(Settings(database_path=self.root / "state.db"))
        database.migrate()
        _upsert_campaigns(database, [self.campaign], adapter_name="content-rewards")
        output = StringIO()
        with redirect_stdout(output):
            status = _campaign_rank(database)
        self.assertEqual(status, 0)
        rendered = output.getvalue()
        self.assertIn(r"Safe\x1b[31mred\x07\x0d\x0a\u202e", rendered)
        self.assertNotIn("\x1b", rendered)
        self.assertNotIn("\x07", rendered)
        self.assertNotIn("\r", rendered)
        self.assertNotIn("\u202e", rendered)


class MediaPipelineTests(unittest.TestCase):
    def test_render_cli_defaults_inside_the_configured_media_root(self):
        args = _parser().parse_args(["render", "candidate-id"])
        self.assertEqual(args.output_dir, Path("media/renders"))

    def test_instagram_authorize_cli_is_opt_in_and_defaults_to_bounded_wait(self):
        args = _parser().parse_args(["instagram", "authorize"])
        self.assertEqual(args.instagram_command, "authorize")
        self.assertEqual(args.timeout_seconds, 300)
        alias = _parser().parse_args(["instagram", "auth", "--timeout-seconds", "30"])
        self.assertEqual(alias.instagram_command, "auth")
        self.assertEqual(alias.timeout_seconds, 30)

    @classmethod
    def setUpClass(cls):
        cls._temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls._temp.name)
        cls.sample = cls.root / "synthetic-test.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-f",
                "lavfi",
                "-i",
                "testsrc=size=640x360:rate=30",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=440:sample_rate=44100",
                "-t",
                "8",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                str(cls.sample),
            ],
            check=True,
            capture_output=True,
        )

    @classmethod
    def tearDownClass(cls):
        cls._temp.cleanup()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.database = Database(Settings(database_path=self.root / "state.db"))
        self.database.migrate()
        self.storage = self.root / "media"

    def tearDown(self):
        self.temp.cleanup()

    def ingest(self, *, authorized=True):
        return ingest_local_video(
            self.database,
            self.sample,
            storage_root=self.storage,
            authorization_status="AUTHORIZED" if authorized else "PENDING",
            authorization_evidence="User-owned synthetic test video" if authorized else None,
            rights_confirmed=authorized,
        )

    def test_ingestion_hashes_deduplicates_and_tracks_rights(self):
        pending = ingest_local_video(self.database, self.sample, storage_root=self.storage)
        duplicate = ingest_local_video(
            self.database,
            self.sample,
            storage_root=self.storage,
            authorization_status="AUTHORIZED",
            authorization_evidence="New evidence cannot silently override stored rights state",
            rights_confirmed=True,
        )
        self.assertEqual(pending.source_id, duplicate.source_id)
        self.assertEqual(duplicate.authorization_status, "PENDING")
        self.assertFalse(duplicate.publishing_ready)
        authorize_source(
            self.database,
            pending.source_id,
            evidence="The synthetic sample was generated locally for testing.",
            rights_confirmed=True,
        )
        self.assertTrue(get_source(self.database, pending.source_id).publishing_ready)
        with self.assertRaises(SourceValidationError):
            ingest_local_video(
                self.database,
                self.sample,
                storage_root=self.storage,
                authorization_status="AUTHORIZED",
                authorization_evidence="",
                rights_confirmed=False,
            )

    def test_ingestion_rejects_unsupported_duration_and_urls(self):
        with self.assertRaises(SourceValidationError):
            ingest_local_video(
                self.database,
                self.sample,
                storage_root=self.storage,
                max_duration_seconds=2,
            )
        with self.assertRaises((OSError, SourceValidationError)):
            ingest_local_video(
                self.database,
                Path("https://example.com/video.mp4"),
                storage_root=self.storage,
            )

    def test_source_ingestion_counts_storage_quota_once_for_duplicate_media(self):
        source = self.ingest()
        duplicate = self.ingest()
        self.assertEqual(source.source_id, duplicate.source_id)

        connection = self.database.connect()
        try:
            rows = connection.execute(
                "SELECT quantity, unit FROM usage_events WHERE event_type = 'storage_bytes_added'"
            ).fetchall()
        finally:
            connection.close()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0], float(source.file_size_bytes))
        self.assertEqual(rows[0][1], "bytes")

    def test_remote_source_is_recovered_after_local_cache_loss(self):
        remote_storage = _MemoryObjectStorage()
        asset = ingest_local_video(
            self.database,
            self.sample,
            storage_root=self.storage,
            authorization_status="AUTHORIZED",
            authorization_evidence="Synthetic fixture generated locally for tests.",
            rights_confirmed=True,
            storage=remote_storage,
        )
        self.assertEqual(asset.storage_backend, "r2")
        self.assertIn(asset.storage_key, remote_storage.objects)
        asset.storage_path.unlink()

        recovered = get_source(
            self.database,
            asset.source_id,
            storage=remote_storage,
            storage_root=self.storage,
        )
        self.assertTrue(recovered.storage_path.is_file())
        self.assertEqual(recovered.sha256, asset.sha256)
        self.assertEqual(
            hashlib.sha256(recovered.storage_path.read_bytes()).hexdigest(), asset.sha256
        )

    def test_source_storage_limit_blocks_copy_before_it_starts(self):
        connection = self.database.connect()
        try:
            connection.execute(
                "UPDATE usage_quotas SET limit_value = 1 WHERE quota_key = 'storage_bytes_added'"
            )
            connection.commit()
        finally:
            connection.close()

        with self.assertRaises(QuotaExceeded):
            self.ingest()
        self.assertFalse((self.storage / "sources").exists())

    def test_cpu_transcription_persists_timestamped_words_and_is_idempotent(self):
        source = self.ingest()
        words = [
            SimpleNamespace(
                start=index * 0.45, end=index * 0.45 + 0.4, word=f" {word}", probability=0.9
            )
            for index, word in enumerate(
                "Stop scrolling. Here is the surprising truth about podcast editing.".split()
            )
        ]
        fake_segment = SimpleNamespace(
            start=0.0,
            end=7.5,
            text="Stop scrolling. Here is the surprising truth about podcast editing.",
            words=words,
        )
        fake_info = SimpleNamespace(language="en")

        class FakeModel:
            def __init__(self, model, **kwargs):
                self.model = model
                self.kwargs = kwargs

            def transcribe(self, audio, **kwargs):
                return iter([fake_segment]), fake_info

        result = transcribe_source(
            self.database,
            source.source_id,
            model_name="tiny",
            model_factory=FakeModel,
        )
        self.assertEqual(result.status, "COMPLETE")
        self.assertEqual(result.language, "en")
        self.assertGreater(len(result.segments[0].words), 3)
        self.assertTrue(result.segments[0].words[0].start == 0)
        self.assertEqual(
            load_transcript(self.database, source.source_id).transcript_id, result.transcript_id
        )
        cached = transcribe_source(
            self.database,
            source.source_id,
            model_name="tiny",
            model_factory=lambda *args, **kwargs: self.fail(
                "cached transcript should avoid model initialization"
            ),
        )
        self.assertEqual(cached.transcript_id, result.transcript_id)
        connection = self.database.connect()
        try:
            count = connection.execute(
                "SELECT COUNT(*) FROM transcripts WHERE source_id = ?", (source.source_id,)
            ).fetchone()[0]
            stored = json.loads(
                connection.execute(
                    "SELECT segments_json FROM transcripts WHERE source_id = ?",
                    (source.source_id,),
                ).fetchone()[0]
            )
        finally:
            connection.close()
        self.assertEqual(count, 1)
        self.assertIn("words", stored[0])

    def test_faster_whisper_audio_decoder_is_compatible_with_installed_pyav(self):
        try:
            from faster_whisper.audio import decode_audio
        except ImportError:
            self.skipTest("install the optional processing extra to test PyAV decoding")

        samples = decode_audio(str(self.sample))
        self.assertGreater(len(samples), 0)

    def test_scene_silence_and_explainable_clip_candidates(self):
        source = self.ingest()
        intervals = detect_scenes(self.database, source.source_id, threshold=0.5)
        self.assertEqual(intervals[0][0], 0.0)
        self.assertAlmostEqual(intervals[-1][1], source.duration_seconds, delta=0.1)
        with patch("clipforge.intelligence.subprocess.run", side_effect=AssertionError):
            self.assertEqual(
                detect_scenes(self.database, source.source_id, threshold=0.5), intervals
            )
        self.assertIsInstance(detect_silences(source.storage_path), list)
        words = [
            SimpleNamespace(
                start=index * 0.45, end=index * 0.45 + 0.4, word=f" {word}", probability=0.9
            )
            for index, word in enumerate(
                "Stop scrolling. Here is the surprising truth about podcast editing.".split()
            )
        ]
        segment = {
            "start": 0.0,
            "end": 7.5,
            "text": "Stop scrolling. Here is the surprising truth about podcast editing.",
            "words": [
                {
                    "start": word.start,
                    "end": word.end,
                    "text": word.word,
                    "probability": word.probability,
                }
                for word in words
            ],
        }
        connection = self.database.connect()
        try:
            connection.execute(
                "INSERT INTO transcripts (id, source_id, language, model_name, status, "
                "segments_json) "
                "VALUES ('transcript-1', ?, 'en', 'test-model', 'COMPLETE', ?)",
                (source.source_id, json.dumps([segment])),
            )
            connection.commit()
        finally:
            connection.close()
        score = score_transcript_candidate(
            segment["text"],
            duration=7.5,
            width=source.width,
            height=source.height,
            has_audio=source.has_audio,
        )
        self.assertEqual(
            score["heuristics"]["method"],
            "transparent lexical and ffprobe metadata heuristic; no semantic model",
        )
        self.assertEqual(score["heuristics"]["speaker_segmentation"], "UNKNOWN")
        first = generate_clip_candidates(
            self.database,
            source.source_id,
            minimum_duration=2,
            maximum_duration=10,
        )
        again = generate_clip_candidates(
            self.database,
            source.source_id,
            minimum_duration=2,
            maximum_duration=10,
        )
        self.assertEqual(first[0].candidate_id, again[0].candidate_id)
        self.assertIsNotNone(first[0].score)
        self.assertEqual(first[0].quality_status, "READY")

    def test_vertical_render_keeps_subtitles_visible_after_nonzero_seek(self):
        solid_sample = self.root / "solid-color-test.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-f",
                "lavfi",
                "-i",
                "color=c=red:size=640x360:rate=30",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=440:sample_rate=44100",
                "-t",
                "8",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                str(solid_sample),
            ],
            check=True,
            capture_output=True,
        )
        source = ingest_local_video(
            self.database,
            solid_sample,
            storage_root=self.storage,
            authorization_status="AUTHORIZED",
            authorization_evidence="Solid-color synthetic test video generated locally.",
            rights_confirmed=True,
        )
        transcript_segment = {
            "start": 0.0,
            "end": 7.5,
            "text": "Stop scrolling. Here is the surprising truth about podcast editing.",
            "words": [],
        }
        connection = self.database.connect()
        try:
            connection.execute(
                "INSERT INTO transcripts (id, source_id, language, model_name, status, "
                "segments_json) "
                "VALUES ('transcript-1', ?, 'en', 'test-model', 'COMPLETE', ?)",
                (source.source_id, json.dumps([transcript_segment])),
            )
            connection.execute(
                "INSERT INTO clip_candidates (id, source_id, start_seconds, end_seconds, "
                "transcript_text, score, score_components_json, quality_status) "
                "VALUES ('candidate-1', ?, 4, 7.5, ?, 80, '{}', 'READY')",
                (source.source_id, transcript_segment["text"]),
            )
            connection.commit()
        finally:
            connection.close()
        remote_storage = _MemoryObjectStorage()
        rendered = render_candidate(
            self.database,
            "candidate-1",
            output_root=self.root / "renders",
            width=270,
            height=480,
            minimum_duration_seconds=2,
            storage=remote_storage,
            storage_root=self.storage,
        )
        self.assertTrue(rendered.validation.valid, rendered.validation.errors)
        self.assertEqual((rendered.validation.width, rendered.validation.height), (270, 480))
        self.assertEqual(rendered.validation.video_codec, "h264")
        self.assertEqual(rendered.validation.audio_codec, "aac")
        self.assertTrue(rendered.thumbnail_path.is_file())
        self.assertTrue(rendered.publishing_ready)
        self.assertIn(f"renders/candidate-1/{rendered.sha256}.mp4", remote_storage.objects)
        rendered.output_path.unlink()
        recovered = render_candidate(
            self.database,
            "candidate-1",
            output_root=self.root / "renders",
            width=270,
            height=480,
            minimum_duration_seconds=2,
            storage=remote_storage,
            storage_root=self.storage,
        )
        self.assertTrue(recovered.output_path.is_file())
        self.assertEqual(recovered.sha256, rendered.sha256)
        frame = subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-hide_banner",
                "-loglevel",
                "error",
                "-ss",
                "1",
                "-i",
                str(recovered.output_path),
                "-frames:v",
                "1",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "gray",
                "-",
            ],
            check=True,
            capture_output=True,
        ).stdout
        self.assertEqual(len(frame), 270 * 480)
        subtitle_zone = frame[360 * 270 : 460 * 270]
        self.assertGreater(sum(pixel > 200 for pixel in subtitle_zone), 50)
        again = render_candidate(
            self.database,
            "candidate-1",
            output_root=self.root / "renders",
            width=270,
            height=480,
            minimum_duration_seconds=2,
            storage=remote_storage,
            storage_root=self.storage,
        )
        self.assertEqual(rendered.asset_id, again.asset_id)
        self.assertTrue(
            validate_render(recovered.output_path, expected_width=270, expected_height=480).valid
        )

        recovered.output_path.write_bytes(b"damaged cached render")
        repaired = render_candidate(
            self.database,
            "candidate-1",
            output_root=self.root / "renders",
            width=270,
            height=480,
            minimum_duration_seconds=2,
            storage_root=self.storage,
        )
        self.assertTrue(repaired.validation.valid)
        self.assertEqual(
            hashlib.sha256(repaired.output_path.read_bytes()).hexdigest(), repaired.sha256
        )

    def test_render_requires_candidate_quality_gate(self):
        source = self.ingest()
        connection = self.database.connect()
        try:
            connection.execute(
                "INSERT INTO clip_candidates (id, source_id, start_seconds, end_seconds, "
                "transcript_text, score_components_json) VALUES ('pending', ?, 0, 4, 'text', '{}')",
                (source.source_id,),
            )
            connection.commit()
        finally:
            connection.close()
        with self.assertRaisesRegex(RenderError, "quality review"):
            render_candidate(self.database, "pending", output_root=self.root / "renders")


if __name__ == "__main__":
    unittest.main()
