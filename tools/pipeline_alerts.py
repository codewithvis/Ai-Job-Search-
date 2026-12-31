#!/usr/bin/env python3
"""Pipeline health alerts and offline .ics calendar export.

Reads job_search_tracker.csv via tools/report_data.py (stdlib only) to flag:
- overdue_deadlines: open/drafted items whose deadline has passed
- upcoming_deadlines: deadlines due within the next N days (default 7)
- stale_followups: active applications quiet for >= N days (default 10)
- drafts: drafted applications not yet submitted

Also supports exporting deadlines as a standard offline iCalendar (.ics) file.

Usage:
    python tools/pipeline_alerts.py
    python tools/pipeline_alerts.py --root path/to/repo --stale-days 10 --json
    python tools/pipeline_alerts.py --ics deadlines.ics
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from report_data import load, when  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def _parse_iso_date(value: str) -> datetime.date | None:
    text = (value or "").strip()
    if not text:
        return None
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", text)
    if not m:
        return None
    try:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def compute_alerts(
    root: str | Path = ROOT,
    *,
    today: datetime.date | None = None,
    stale_days: int = 10,
    upcoming_days: int = 7,
) -> dict:
    ref = today or datetime.date.today()
    data = load(str(root))
    rows = data["rows"]

    overdue: list[dict] = []
    upcoming: list[dict] = []
    stale: list[dict] = []
    drafts: list[dict] = []

    for r in rows:
        bucket = r.get("_b", "")
        entry = {
            "company": r.get("company", ""),
            "role": r.get("role", ""),
            "status": r.get("status", ""),
            "date": r.get("date", ""),
            "deadline": r.get("deadline", ""),
        }
        if bucket == "Drafted":
            drafts.append(entry)

        if bucket in ("Drafted", "Active"):
            dl = _parse_iso_date(r.get("deadline", ""))
            if dl is not None:
                delta = (dl - ref).days
                if delta < 0:
                    overdue.append({**entry, "days_overdue": -delta})
                elif delta <= upcoming_days:
                    upcoming.append({**entry, "days_left": delta})

        if bucket == "Active":
            parsed = when(r.get("date", ""))
            if parsed is not None:
                applied_date = parsed[0]
                age = (ref - applied_date).days
                if age >= stale_days:
                    stale.append({**entry, "days_since_applied": age})

    overdue.sort(key=lambda x: -x["days_overdue"])
    upcoming.sort(key=lambda x: x["days_left"])
    stale.sort(key=lambda x: -x["days_since_applied"])

    return {
        "today": ref.isoformat(),
        "stale_days": stale_days,
        "upcoming_days": upcoming_days,
        "overdue_deadlines": overdue,
        "upcoming_deadlines": upcoming,
        "stale_followups": stale,
        "drafts": drafts,
    }


def _ics_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def render_ics(alerts: dict) -> str:
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//ai-job-search//pipeline_alerts//EN",
        "CALSCALE:GREGORIAN",
    ]
    events = alerts["overdue_deadlines"] + alerts["upcoming_deadlines"]
    for idx, ev in enumerate(events, start=1):
        dl = _parse_iso_date(ev.get("deadline", ""))
        if dl is None:
            continue
        dt_start = dl.strftime("%Y%m%d")
        dt_end = (dl + datetime.timedelta(days=1)).strftime("%Y%m%d")
        summary = _ics_escape(f"Application deadline: {ev['company']} — {ev['role']}")
        uid = f"deadline-{idx}-{dt_start}@ai-job-search.local"
        lines.extend([
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTART;VALUE=DATE:{dt_start}",
            f"DTEND;VALUE=DATE:{dt_end}",
            f"SUMMARY:{summary}",
            "END:VEVENT",
        ])
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


def format_report(alerts: dict) -> str:
    lines = [f"Pipeline Alerts ({alerts['today']})", ""]
    sections = [
        ("Overdue deadlines", alerts["overdue_deadlines"], lambda x: f"{x['company']} — {x['role']} ({x['days_overdue']}d overdue, due {x['deadline']})"),
        (f"Upcoming deadlines (next {alerts['upcoming_days']}d)", alerts["upcoming_deadlines"], lambda x: f"{x['company']} — {x['role']} (in {x['days_left']}d, due {x['deadline']})"),
        (f"Stale follow-ups (>= {alerts['stale_days']}d)", alerts["stale_followups"], lambda x: f"{x['company']} — {x['role']} ({x['days_since_applied']}d quiet, applied {x['date']})"),
        ("Unsent drafts", alerts["drafts"], lambda x: f"{x['company']} — {x['role']} (status: {x['status']})"),
    ]
    for title, items, fmt in sections:
        lines.append(f"## {title} ({len(items)})")
        if items:
            for item in items:
                lines.append(f"  - {fmt(item)}")
        else:
            lines.append("  - none")
        lines.append("")
    return "\n".join(lines).rstrip()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Report overdue deadlines, stale follow-ups, and unsent drafts.")
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository root")
    parser.add_argument("--stale-days", type=int, default=10, help="Days without update before flagging follow-up")
    parser.add_argument("--upcoming-days", type=int, default=7, help="Upcoming deadline window in days")
    parser.add_argument("--today", type=str, default=None, help="Override today's date (YYYY-MM-DD)")
    parser.add_argument("--ics", type=Path, default=None, help="Write deadline calendar events to an .ics file")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    today = _parse_iso_date(args.today) if args.today else None
    if args.today and today is None:
        print(f"error: invalid --today date {args.today!r} (expected YYYY-MM-DD)", file=sys.stderr)
        return 2

    alerts = compute_alerts(
        args.root.resolve(),
        today=today,
        stale_days=max(1, args.stale_days),
        upcoming_days=max(0, args.upcoming_days),
    )
    if args.ics is not None:
        args.ics.write_text(render_ics(alerts), encoding="utf-8")
    if args.json:
        print(json.dumps(alerts, indent=2))
    else:
        print(format_report(alerts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
