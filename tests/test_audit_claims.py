"""Unit tests for tools/audit_claims.py."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS_DIR = str(Path(__file__).resolve().parent.parent / "tools")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

import audit_claims  # noqa: E402


class AuditClaimsTests(unittest.TestCase):
    def _base_ir(self, *, sourced: bool = True) -> dict:
        bullet = (
            {"text": "Reduced latency by 40% across 12 services.", "source": "cv.pdf#p1"}
            if sourced
            else "Reduced latency by 40% across 12 services."
        )
        return {
            "identity": {"name": "Alex", "email": "alex@example.com"},
            "experience": [{"title": "SWE", "company": "Acme", "dates": "2023-2026", "bullets": [bullet]}],
            "education": [],
        }

    def test_clean_sourced_draft_passes(self):
        res = audit_claims.audit(self._base_ir(sourced=True), "Cut latency by 40% across 12 services.")
        self.assertTrue(res["ok"])
        self.assertEqual(res["unsourced_bullets"], [])
        self.assertEqual(res["unverified_metrics"], [])

    def test_flags_unsourced_bullets_and_invented_metrics(self):
        res = audit_claims.audit(
            self._base_ir(sourced=False),
            "Reduced latency by 85% and saved $250k annually.",
        )
        self.assertFalse(res["ok"])
        self.assertEqual(len(res["unsourced_bullets"]), 1)
        self.assertIn("85%", res["unverified_metrics"])
        self.assertIn("$250k", res["unverified_metrics"])

    def test_cli_json_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            ir_path = Path(tmp) / "cv.json"
            draft_path = Path(tmp) / "draft.txt"
            ir_path.write_text(json.dumps(self._base_ir(sourced=True)), encoding="utf-8")
            draft_path.write_text("Saved 99% of compute costs.", encoding="utf-8")

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = audit_claims.main(["--ir", str(ir_path), "--draft", str(draft_path), "--json"])
            self.assertEqual(code, 1)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["unverified_metrics"], ["99%"])


if __name__ == "__main__":
    unittest.main()
