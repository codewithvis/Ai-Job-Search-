"""Unit tests for tools/calibrate.py."""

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

import calibrate  # noqa: E402


class CalibrateTests(unittest.TestCase):
    def _write_fixture(self, tmp: str) -> Path:
        root = Path(tmp)
        tracker = root / "job_search_tracker.csv"
        tracker.write_text(
            "date,company,role,status,sector,channel\n"
            "2026-01-01,A,Eng,interview,Climate,referral\n"
            "2026-01-02,B,Eng,offer,Climate,referral\n"
            "2026-01-03,C,Eng,rejected,Climate,referral\n"
            "2026-01-04,D,Eng,rejected,AdTech,cold\n"
            "2026-01-05,E,Eng,rejected,AdTech,cold\n"
            "2026-01-06,F,Eng,no_response,AdTech,cold\n"
            "2026-01-07,G,Eng,drafted,Climate,referral\n",
            encoding="utf-8",
        )
        return root

    def test_compute_calibration_excludes_drafted_and_surfaces_signals(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._write_fixture(tmp)
            cal = calibrate.compute_calibration(root, min_samples=3)
            self.assertEqual(cal["total_sent"], 6)
            self.assertEqual(cal["interviews"], 2)
            self.assertEqual(cal["offers"], 1)
            self.assertAlmostEqual(cal["baseline_interview_rate"], 2 / 6, places=3)

            by_channel = {g["group"]: g for g in cal["by_channel"]}
            self.assertAlmostEqual(by_channel["referral"]["interview_rate"], 2 / 3, places=3)
            self.assertEqual(by_channel["cold"]["interview"], 0)
            self.assertTrue(any("Strong channel: 'referral'" in s for s in cal["signals"]))
            self.assertTrue(any("Zero interviews from channel 'cold'" in s for s in cal["signals"]))

    def test_cli_json_and_markdown(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._write_fixture(tmp)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = calibrate.main(["--root", str(root), "--json"])
            self.assertEqual(code, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["total_sent"], 6)

            md_buf = io.StringIO()
            with contextlib.redirect_stdout(md_buf):
                code = calibrate.main(["--root", str(root)])
            self.assertEqual(code, 0)
            self.assertIn("# Funnel Calibration Report", md_buf.getvalue())
            self.assertIn("referral", md_buf.getvalue())


if __name__ == "__main__":
    unittest.main()
