#!/usr/bin/env python3
"""Outcome-driven calibration report for the job search funnel.

Reuses tools/report_data.py (stdlib only) to summarize interview conversion
rates by channel and sector, helping calibrate 04-job-evaluation.md and
search priorities against real application outcomes.

Usage:
    python tools/calibrate.py
    python tools/calibrate.py --root path/to/repo --min-samples 3
    python tools/calibrate.py --json
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from report_data import HIRED, INTERVIEW, OFFER, load  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def _group_stats(rows: list[dict], field: str, fallback: str) -> list[dict]:
    buckets: dict[str, dict] = collections.defaultdict(
        lambda: {"applied": 0, "interview": 0, "offer": 0, "hired": 0}
    )
    for r in rows:
        key = (r.get(field) or "").strip() or fallback
        b = buckets[key]
        b["applied"] += 1
        stage = r.get("_stage", 0)
        if stage >= INTERVIEW:
            b["interview"] += 1
        if stage >= OFFER:
            b["offer"] += 1
        if stage >= HIRED:
            b["hired"] += 1

    out = []
    for key, b in buckets.items():
        applied = b["applied"]
        rate = b["interview"] / applied if applied else 0.0
        out.append({
            "group": key,
            "applied": applied,
            "interview": b["interview"],
            "offer": b["offer"],
            "hired": b["hired"],
            "interview_rate": round(rate, 4),
        })
    out.sort(key=lambda item: (-item["interview_rate"], -item["applied"], item["group"].lower()))
    return out


def compute_calibration(root: str | Path = ROOT, min_samples: int = 3) -> dict:
    data = load(str(root))
    sent = data["sent"]
    total = len(sent)
    interviews = sum(1 for r in sent if r.get("_stage", 0) >= INTERVIEW)
    offers = sum(1 for r in sent if r.get("_stage", 0) >= OFFER)
    hired = sum(1 for r in sent if r.get("_stage", 0) >= HIRED)
    baseline = interviews / total if total else 0.0

    by_channel = _group_stats(sent, "channel", "other")
    by_sector = _group_stats(sent, "sector", "Unspecified")

    signals: list[str] = []
    if total < min_samples:
        signals.append(
            f"Only {total} submitted application(s) recorded (minimum {min_samples} for calibration signals)."
        )
    else:
        for label, groups in (("channel", by_channel), ("sector", by_sector)):
            for g in groups:
                if g["applied"] < min_samples:
                    continue
                if g["interview_rate"] >= baseline + 0.15 and g["interview"] > 0:
                    signals.append(
                        f"Strong {label}: '{g['group']}' converts at "
                        f"{g['interview_rate'] * 100:.0f}% ({g['interview']}/{g['applied']}) "
                        f"vs {baseline * 100:.0f}% baseline."
                    )
                elif g["interview"] == 0 and g["applied"] >= min_samples:
                    signals.append(
                        f"Zero interviews from {label} '{g['group']}' "
                        f"(0/{g['applied']}) — review targeting or pitch."
                    )

    return {
        "total_sent": total,
        "interviews": interviews,
        "offers": offers,
        "hired": hired,
        "baseline_interview_rate": round(baseline, 4),
        "min_samples": min_samples,
        "by_channel": by_channel,
        "by_sector": by_sector,
        "signals": signals,
    }


def format_markdown(cal: dict) -> str:
    lines = [
        "# Funnel Calibration Report",
        "",
        f"- **Submitted:** {cal['total_sent']}",
        f"- **Interviews:** {cal['interviews']} ({cal['baseline_interview_rate'] * 100:.0f}%)",
        f"- **Offers:** {cal['offers']}",
        f"- **Hired:** {cal['hired']}",
        "",
    ]

    for title, key in (("By Channel", "by_channel"), ("By Sector", "by_sector")):
        lines.append(f"## {title}")
        lines.append("")
        rows = cal[key]
        if not rows:
            lines.append("_No submitted applications yet._")
            lines.append("")
            continue
        lines.append("| Group | Applied | Interviews | Rate | Offers | Hired |")
        lines.append("|---|---:|---:|---:|---:|---:|")
        for g in rows:
            lines.append(
                f"| {g['group']} | {g['applied']} | {g['interview']} | "
                f"{g['interview_rate'] * 100:.0f}% | {g['offer']} | {g['hired']} |"
            )
        lines.append("")

    lines.append("## Calibration Signals")
    lines.append("")
    if cal["signals"]:
        for sig in cal["signals"]:
            lines.append(f"- {sig}")
    else:
        lines.append("- No strong deviation from baseline yet.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Analyze application outcomes to calibrate job evaluation.")
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository root containing job_search_tracker.csv")
    parser.add_argument("--min-samples", type=int, default=3, help="Minimum applications per group for signals")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    cal = compute_calibration(args.root.resolve(), min_samples=max(1, args.min_samples))
    if args.json:
        print(json.dumps(cal, indent=2))
    else:
        print(format_markdown(cal))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
