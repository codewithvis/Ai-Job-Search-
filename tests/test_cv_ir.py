"""Unit tests for tools/cv_ir.py."""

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

import cv_ir  # noqa: E402

SAMPLE_IR = {
    "identity": {
        "name": "Alex Example",
        "email": "alex@example.com",
        "location": "Remote",
        "github": "https://github.com/alex-example",
    },
    "summary": "Backend engineer focused on Python APIs and reliable pipelines.",
    "skills": {"Languages": ["Python", "SQL"], "Infra": ["Docker", "PostgreSQL"]},
    "experience": [
        {
            "title": "Software Engineer",
            "company": "Acme Corp",
            "dates": "2023-Present",
            "bullets": [
                {"text": "Reduced API latency by 40% using async workers.", "source": "cv.pdf#p1"},
                "Automated CI checks with pytest and GitHub Actions.",
            ],
        }
    ],
    "education": [
        {
            "degree": "B.Sc. Computer Science",
            "institution": "State University",
            "dates": "2019-2023",
            "bullets": [],
        }
    ],
}


class CvIrTests(unittest.TestCase):
    def test_valid_ir_has_no_errors(self):
        self.assertEqual(cv_ir.validate_ir(SAMPLE_IR), [])

    def test_missing_identity_email_fails_validation(self):
        bad = dict(SAMPLE_IR, identity={"name": "Alex"})
        errs = cv_ir.validate_ir(bad)
        self.assertTrue(any("identity.email" in e for e in errs))

    def test_render_text_and_typst_escape_special_chars(self):
        txt = cv_ir.render_text(SAMPLE_IR)
        self.assertIn("Alex Example", txt)
        self.assertIn("alex@example.com", txt)
        self.assertIn("Reduced API latency by 40%", txt)

        typ = cv_ir.render_typst(SAMPLE_IR)
        self.assertIn("= Alex Example", typ)
        self.assertIn("== Experience", typ)
        self.assertIn("alex\\@example.com", typ)

    def test_cli_validate_and_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            ir_path = Path(tmp) / "cv.json"
            out_path = Path(tmp) / "cv.typ"
            ir_path.write_text(json.dumps(SAMPLE_IR), encoding="utf-8")

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(cv_ir.main(["validate", str(ir_path)]), 0)
            self.assertIn("cv_ir: OK", buf.getvalue())

            buf2 = io.StringIO()
            with contextlib.redirect_stdout(buf2):
                self.assertEqual(cv_ir.main(["render", str(ir_path), "--format", "typst", "--out", str(out_path)]), 0)
            self.assertTrue(out_path.is_file())
            self.assertIn("= Alex Example", out_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
