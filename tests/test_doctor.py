"""Unit tests for tools/doctor.py."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS_DIR = str(Path(__file__).resolve().parent.parent / "tools")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

import doctor  # noqa: E402


class DoctorTests(unittest.TestCase):
    def _make_workspace(self, tmp: str, *, personalized: bool = False, with_doc: bool = False, with_portal: bool = False, with_git: bool = False) -> Path:
        root = Path(tmp)
        (root / "CLAUDE.md").write_text(
            "# Job Application Assistant for Jane Doe\n" if personalized else "# Job Application Assistant for [YOUR_NAME]\n",
            encoding="utf-8",
        )
        docs = root / "documents" / "cv"
        docs.mkdir(parents=True)
        (root / "documents" / "README.md").write_text("# Docs\n", encoding="utf-8")
        (docs / ".gitkeep").write_text("", encoding="utf-8")
        if with_doc:
            (docs / "resume.pdf").write_bytes(b"%PDF-1.4")
        if with_portal:
            portal = root / ".agents" / "skills" / "demo-search"
            portal.mkdir(parents=True)
            (portal / "SKILL.md").write_text("---\nname: demo-search\n---\n", encoding="utf-8")
        if with_git:
            (root / ".git").mkdir()
        return root

    def test_fresh_workspace_reports_warnings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_workspace(tmp)
            report = doctor.run_checks(root)
            by_name = {c["name"]: c for c in report["checks"]}
            self.assertEqual(by_name["git_repo"]["status"], "warning")
            self.assertEqual(by_name["profile_setup"]["status"], "warning")
            self.assertEqual(by_name["documents"]["status"], "warning")
            self.assertEqual(by_name["portal_skills"]["status"], "warning")

    def test_ready_workspace_reports_ok(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_workspace(tmp, personalized=True, with_doc=True, with_portal=True, with_git=True)
            report = doctor.run_checks(root)
            by_name = {c["name"]: c for c in report["checks"]}
            self.assertEqual(by_name["git_repo"]["status"], "ok")
            self.assertEqual(by_name["profile_setup"]["status"], "ok")
            self.assertEqual(by_name["documents"]["status"], "ok")
            self.assertEqual(by_name["portal_skills"]["status"], "ok")

    def test_cli_mocking_and_json_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_workspace(tmp, personalized=True)
            with mock.patch("doctor.shutil.which", side_effect=lambda cmd: f"/usr/bin/{cmd}" if cmd == "git" else None):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    code = doctor.main(["--json", "--root", str(root)])
            self.assertEqual(code, 0)
            payload = json.loads(buf.getvalue())
            by_name = {c["name"]: c for c in payload["checks"]}
            self.assertEqual(by_name["git"]["status"], "ok")
            self.assertEqual(by_name["bun"]["status"], "missing")
            self.assertEqual(payload["summary"]["error"], 0)

    def test_missing_claude_md_returns_error_exit_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = doctor.main(["--root", tmp])
            self.assertEqual(code, 1)
            self.assertIn("[ERR]", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
