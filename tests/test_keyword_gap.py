"""Unit tests for tools/keyword_gap.py."""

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

import keyword_gap  # noqa: E402


class KeywordGapTests(unittest.TestCase):
    def test_categorizes_exact_synonym_and_gap(self):
        posting = "Python Kubernetes PostgreSQL Rust distributed distributed"
        cv = "Built services in Python with k8s and Postgres."
        res = keyword_gap.analyze(posting, cv, top_n=10)
        self.assertIn("python", res["exact_matches"])
        syn_terms = {p["posting_term"]: p["cv_match"] for p in res["stem_or_synonym_matches"]}
        self.assertEqual(syn_terms.get("kubernetes"), "k8s")
        self.assertEqual(syn_terms.get("postgresql"), "postgres")
        self.assertIn("rust", res["gaps"])
        self.assertIn("distributed", res["gaps"])

    def test_cli_json_and_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "posting.txt"
            c = Path(tmp) / "cv.txt"
            p.write_text("Python Docker GraphQL", encoding="utf-8")
            c.write_text("Python containers", encoding="utf-8")

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(keyword_gap.main(["--posting", str(p), "--cv", str(c), "--json"]), 0)
            payload = json.loads(buf.getvalue())
            self.assertIn("python", payload["exact_matches"])
            self.assertIn("graphql", payload["gaps"])


if __name__ == "__main__":
    unittest.main()
