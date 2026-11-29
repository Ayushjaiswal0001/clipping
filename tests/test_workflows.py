"""Static safety checks for repository GitHub Actions workflows."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_DIR = ROOT / ".github" / "workflows"
WORKFLOWS = sorted(WORKFLOW_DIR.glob("*.yml"))
CHECKOUT_RE = re.compile(
    r"(?m)^\s*-\s+name:.*?^\s+uses: actions/checkout@[^\r\n]+\r?\n"
    r"\s+with:\r?\n\s+persist-credentials: false\s*$",
    re.DOTALL,
)
ACTION_RE = re.compile(r"(?m)^\s+uses:\s+([^@\s]+)@([^\s#]+)")


class WorkflowSafetyTests(unittest.TestCase):
    def test_workflows_exist_and_have_read_only_permissions(self) -> None:
        self.assertEqual(len(WORKFLOWS), 9)
        for path in WORKFLOWS:
            with self.subTest(workflow=path.name):
                content = path.read_text(encoding="utf-8")
                self.assertRegex(content, r"(?m)^permissions:\r?\n  contents: read\s*$")
                self.assertNotRegex(content, r"(?m)^\s+[\w-]+:\s+write(?:-all)?\s*$")

    def test_checkout_credentials_are_not_persisted(self) -> None:
        for path in WORKFLOWS:
            with self.subTest(workflow=path.name):
                content = path.read_text(encoding="utf-8")
                checkout_count = len(re.findall(r"(?m)^\s+uses: actions/checkout@", content))
                self.assertGreater(checkout_count, 0)
                self.assertEqual(len(CHECKOUT_RE.findall(content)), checkout_count)

    def test_external_actions_are_pinned_to_full_commit_shas(self) -> None:
        for path in WORKFLOWS:
            with self.subTest(workflow=path.name):
                content = path.read_text(encoding="utf-8")
                for action, ref in ACTION_RE.findall(content):
                    with self.subTest(action=action):
                        self.assertRegex(ref, r"^[0-9a-f]{40}$")

    def test_runtime_workflows_keep_publishing_and_submissions_disabled(self) -> None:
        protected = {
            "analytics-report.yml",
            "campaign-discovery.yml",
            "operations-recovery.yml",
            "publishing-dry-run.yml",
            "submission-deadlines.yml",
            "turso-smoke.yml",
        }
        for name in protected:
            with self.subTest(workflow=name):
                content = (WORKFLOW_DIR / name).read_text(encoding="utf-8")
                self.assertIn('CLIPFORGE_PUBLISHING_ENABLED: "false"', content)
                self.assertIn('CLIPFORGE_SUBMISSION_ENABLED: "false"', content)

    def test_scheduled_jobs_require_explicit_automation_variable(self) -> None:
        scheduled = {
            "analytics-report.yml",
            "campaign-discovery.yml",
            "operations-recovery.yml",
        }
        for name in scheduled:
            with self.subTest(workflow=name):
                content = (WORKFLOW_DIR / name).read_text(encoding="utf-8")
                self.assertIn("schedule:", content)
                self.assertRegex(
                    content,
                    r"github\.event_name == 'workflow_dispatch'.*"
                    r"vars\.CLIPFORGE_AUTOMATION_ENABLED == 'true'",
                )

    def test_submission_deadline_workflow_is_manual_only(self) -> None:
        content = (WORKFLOW_DIR / "submission-deadlines.yml").read_text(encoding="utf-8")
        self.assertIn("workflow_dispatch:", content)
        self.assertNotIn("schedule:", content)
        self.assertIn("GitHub cron may be delayed", content)

    def test_authorized_sintel_ingestion_is_manual_pinned_and_idempotent(self) -> None:
        content = (WORKFLOW_DIR / "sintel-source-enqueue.yml").read_text(encoding="utf-8")
        self.assertIn("workflow_dispatch:", content)
        self.assertNotIn("schedule:", content)
        self.assertNotIn("push:", content)
        self.assertRegex(content, r"(?m)^permissions:\r?\n  contents: read\s*$")
        expected_source_hash = "1dc6f2ca9762dfcc7d1b1843129a3e4f351d1fe935dea2241c7b359c11ebc1d8"
        self.assertIn(f"SINTEL_SOURCE_SHA256: {expected_source_hash}", content)
        self.assertIn('SINTEL_SOURCE_SIZE: "129241752"', content)
        self.assertIn("--source-kind AUTHORIZED_URL", content)
        self.assertIn("--rights-confirmed", content)
        self.assertIn("© copyright Blender Foundation | durian.blender.org", content)
        self.assertIn("uv run --locked clipforge jobs enqueue-transcription", content)
        self.assertIn(
            'idempotency_key=f"transcribe:{args.source_id}:small:cpu-int8"',
            (ROOT / "src" / "clipforge" / "cli.py").read_text(encoding="utf-8"),
        )
        self.assertIn('CLIPFORGE_PUBLISHING_ENABLED: "false"', content)
        self.assertIn('CLIPFORGE_SUBMISSION_ENABLED: "false"', content)

    def test_transcription_worker_is_manual_opt_in_and_cloud_secret_gated(self) -> None:
        content = (WORKFLOW_DIR / "operations-recovery.yml").read_text(encoding="utf-8")
        self.assertRegex(
            content,
            r"run_transcription_worker:\s*\n\s+description:.*\n"
            r"\s+required: true\n\s+default: false\n\s+type: boolean",
        )
        self.assertRegex(
            content,
            r"transcription-worker:\s*\n\s+needs:.*\n\s+if:.*"
            r"github\.event_name == 'workflow_dispatch'"
            r"\s*&&\s*inputs\.run_transcription_worker",
        )
        self.assertIn("CLIPFORGE_MEDIA_STORAGE_BACKEND: r2", content)
        self.assertIn("CLIPFORGE_S3_REGION: auto", content)
        for secret in (
            "TURSO_DATABASE_URL",
            "TURSO_AUTH_TOKEN",
            "CLIPFORGE_S3_ENDPOINT_URL",
            "CLIPFORGE_S3_BUCKET",
            "CLIPFORGE_S3_ACCESS_KEY_ID",
            "CLIPFORGE_S3_SECRET_ACCESS_KEY",
        ):
            with self.subTest(secret=secret):
                self.assertIn(f"secrets.{secret}", content)
        self.assertIn("uv sync --locked --extra dev --extra processing --extra storage", content)
        self.assertIn("sudo apt-get install --yes ffmpeg", content)
        self.assertIn("uv run --locked clipforge setup", content)
        self.assertIn("uv run --locked clipforge jobs work", content)
        self.assertIn("timeout-minutes: 360", content)
        self.assertIn('CLIPFORGE_PUBLISHING_ENABLED: "false"', content)
        self.assertIn('CLIPFORGE_SUBMISSION_ENABLED: "false"', content)
        self.assertIn("persist-credentials: false", content)

    def test_worker_requires_successful_storage_preflight(self) -> None:
        content = (WORKFLOW_DIR / "operations-recovery.yml").read_text(encoding="utf-8")
        self.assertRegex(
            content,
            r"run_storage_probe:\s*\n\s+description:.*\n"
            r"\s+required: true\n\s+default: false\n\s+type: boolean",
        )
        self.assertIn("object-storage-probe:", content)
        self.assertIn("inputs.run_storage_probe", content.split("object-storage-probe:", 1)[1])
        worker_section = content.split("transcription-worker:", maxsplit=1)[1]
        self.assertIn("needs: [recover-and-clean, object-storage-probe]", worker_section)
        self.assertIn("inputs.run_storage_probe", worker_section)
        self.assertIn("uv run --locked clipforge storage probe", content)
        self.assertIn("Verify Tigris endpoint and bucket mapping", content)
        self.assertIn("t3.storage.dev", content)
        self.assertIn("clipforge-prod-media", content)

    def test_worker_transcription_lease_exceeds_hard_timeout_with_margin(self) -> None:
        workflow = (WORKFLOW_DIR / "operations-recovery.yml").read_text(encoding="utf-8")
        worker_section = workflow.split("transcription-worker:", maxsplit=1)[1]
        timeout_match = re.search(r"(?m)^\s+timeout-minutes:\s*(\d+)\s*$", worker_section)
        self.assertIsNotNone(timeout_match)

        cli_source = (ROOT / "src" / "clipforge" / "cli.py").read_text(encoding="utf-8")
        lease_match = re.search(r"lock_lease=timedelta\(hours=(\d+)\)", cli_source)
        self.assertIsNotNone(lease_match)
        timeout_minutes = int(timeout_match.group(1))
        lease_minutes = int(lease_match.group(1)) * 60
        self.assertGreaterEqual(lease_minutes, timeout_minutes + 120)


if __name__ == "__main__":
    unittest.main()
