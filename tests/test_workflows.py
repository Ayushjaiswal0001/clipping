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
        self.assertEqual(len(WORKFLOWS), 8)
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


if __name__ == "__main__":
    unittest.main()
