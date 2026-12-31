"""Unit tests for tools/diff_application.py."""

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

import diff_application  # noqa: E402


class DiffApplicationTests(unittest.TestCase):
    def test_diff_text_files(self):
        res = diff_application.diff_lines(
            ["Python engineer", "Built ETL pipelines"],
            ["Senior Python engineer", "Built ETL pipelines", "Led 3 engineers"],
            "v1",
            "v2",
        )
        self.assertEqual(res["added_count"], 2)
        self.assertEqual(res["removed_count"], 1)
        self.assertIn("Led 3 engineers", res["added"])

    def test_cli_json_with_cv_ir(self):
        ir_a = {
            "identity": {"name": "Alex", "email": "alex@example.com"},
            "experience": [{"title": "SWE", "company": "Acme", "dates": "2023", "bullets": ["Old bullet"]}],
            "education": [],
        }
        ir_b = {
            "identity": {"name": "Alex", "email": "alex@example.com"},
            "experience": [{"title": "Senior SWE", "company": "Acme", "dates": "2023", "bullets": ["New bullet"]}],
            "education": [],
        }
        with tempfile.TemporaryDirectory() as tmp:
            a = Path(tmp) / "a.json"
            b = Path(tmp) / "b.json"
            a.write_text(json.dumps(ir_a), encoding="utf-8")
            b.write_text(json.dumps(ir_b), encoding="utf-8")

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(diff_application.main([str(a), str(b), "--json"]), 0)
            payload = json.loads(buf.getvalue())
            self.assertGreater(payload["added_count"], 0)
            self.assertGreater(payload["removed_count"], 0)


if __name__ == "__main__":
    unittest.main()
