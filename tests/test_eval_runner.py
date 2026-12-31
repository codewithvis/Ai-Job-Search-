"""Unit tests for tools/eval_runner.py."""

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

import eval_runner  # noqa: E402


class EvalRunnerTests(unittest.TestCase):
    def test_default_eval_suite_passes(self):
        report = eval_runner.run_evals()
        self.assertGreater(report["total"], 0)
        self.assertEqual(report["failed"], 0)
        self.assertEqual(report["pass_rate"], 1.0)

    def test_detects_failing_expectation(self):
        bad_case = [{
            "id": "forced_failure",
            "mode": "text",
            "raw": "Clean posting about Python.",
            "expect_warn": True,
            "must_contain": ["Python"],
            "must_not_contain": [],
        }]
        report = eval_runner.run_evals(bad_case)
        self.assertEqual(report["failed"], 1)
        self.assertFalse(report["results"][0]["passed"])

    def test_cli_json_and_out_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "eval.json"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = eval_runner.main(["--json", "--out", str(out_path)])
            self.assertEqual(code, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["failed"], 0)
            self.assertTrue(out_path.is_file())


if __name__ == "__main__":
    unittest.main()
