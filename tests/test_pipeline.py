import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from clipforge.cli import _parser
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
from clipforge.transcription import load_transcript, transcribe_source


class MediaPipelineTests(unittest.TestCase):
    def test_render_cli_defaults_inside_the_configured_media_root(self):
        args = _parser().parse_args(["render", "candidate-id"])
        self.assertEqual(args.output_dir, Path("media/renders"))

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

    def test_vertical_render_is_valid_and_idempotent(self):
        source = self.ingest()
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
                "VALUES ('candidate-1', ?, 0, 7.5, ?, 80, '{}', 'READY')",
                (source.source_id, transcript_segment["text"]),
            )
            connection.commit()
        finally:
            connection.close()
        rendered = render_candidate(
            self.database,
            "candidate-1",
            output_root=self.root / "renders",
            width=270,
            height=480,
            minimum_duration_seconds=2,
        )
        self.assertTrue(rendered.validation.valid, rendered.validation.errors)
        self.assertEqual((rendered.validation.width, rendered.validation.height), (270, 480))
        self.assertEqual(rendered.validation.video_codec, "h264")
        self.assertEqual(rendered.validation.audio_codec, "aac")
        self.assertTrue(rendered.thumbnail_path.is_file())
        self.assertTrue(rendered.publishing_ready)
        again = render_candidate(
            self.database,
            "candidate-1",
            output_root=self.root / "renders",
            width=270,
            height=480,
            minimum_duration_seconds=2,
        )
        self.assertEqual(rendered.asset_id, again.asset_id)
        self.assertTrue(
            validate_render(rendered.output_path, expected_width=270, expected_height=480).valid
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
