"""Unit tests for tools/pipeline_alerts.py."""

import contextlib
import datetime
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS_DIR = str(Path(__file__).resolve().parent.parent / "tools")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

import pipeline_alerts  # noqa: E402


class PipelineAlertsTests(unittest.TestCase):
    def _write_tracker(self, tmp: str) -> Path:
        root = Path(tmp)
        (root / "job_search_tracker.csv").write_text(
            "date,deadline,company,role,status\n"
            "2026-01-01,2026-01-10,Alpha,SWE,drafted\n"
            "2026-01-01,2026-01-20,Beta,MLE,applied\n"
            "2026-01-12,2026-01-25,Gamma,Data,applied\n"
            "2026-01-01,2026-01-05,Delta,DevOps,rejected\n",
            encoding="utf-8",
        )
        return root

    def test_detects_overdue_upcoming_stale_and_drafts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._write_tracker(tmp)
            alerts = pipeline_alerts.compute_alerts(
                root,
                today=datetime.date(2026, 1, 15),
                stale_days=10,
                upcoming_days=7,
            )
            self.assertEqual([x["company"] for x in alerts["overdue_deadlines"]], ["Alpha"])
            self.assertEqual([x["company"] for x in alerts["upcoming_deadlines"]], ["Beta"])
            self.assertEqual([x["company"] for x in alerts["stale_followups"]], ["Beta"])
            self.assertEqual([x["company"] for x in alerts["drafts"]], ["Alpha"])

    def test_ics_export_and_json_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._write_tracker(tmp)
            ics_path = Path(tmp) / "deadlines.ics"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = pipeline_alerts.main([
                    "--root", str(root),
                    "--today", "2026-01-15",
                    "--ics", str(ics_path),
                    "--json",
                ])
            self.assertEqual(code, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(len(payload["overdue_deadlines"]), 1)
            ics = ics_path.read_text(encoding="utf-8")
            self.assertIn("BEGIN:VCALENDAR", ics)
            self.assertIn("Alpha", ics)
            self.assertIn("Beta", ics)


if __name__ == "__main__":
    unittest.main()
