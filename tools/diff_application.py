#!/usr/bin/env python3
"""Diff two tailored application drafts (plain text, .tex, or CV IR JSON).

Highlights added, removed, and unchanged lines/bullets so you can compare
what changed between two CV versions or track which framing won interviews.

Stdlib only.

Usage:
    python tools/diff_application.py old_cv.txt new_cv.txt
    python tools/diff_application.py old_cv.json new_cv.json --json
"""

from __future__ import annotations

import argparse
import difflib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cv_ir  # noqa: E402


def _load_lines(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        data = json.loads(text)
        if isinstance(data, dict) and "identity" in data:
            text = cv_ir.render_text(data)
    return text.splitlines()


def diff_lines(old_lines: list[str], new_lines: list[str], old_label: str = "old", new_label: str = "new") -> dict:
    unified = list(difflib.unified_diff(old_lines, new_lines, fromfile=old_label, tofile=new_label, lineterm=""))
    added = [ln[1:] for ln in unified if ln.startswith("+") and not ln.startswith("+++")]
    removed = [ln[1:] for ln in unified if ln.startswith("-") and not ln.startswith("---")]
    ratio = round(difflib.SequenceMatcher(None, old_lines, new_lines).ratio(), 4)
    return {
        "old": old_label,
        "new": new_label,
        "similarity": ratio,
        "added_count": len(added),
        "removed_count": len(removed),
        "added": added,
        "removed": removed,
        "unified_diff": unified,
    }


def format_report(res: dict) -> str:
    header = (
        f"Application Diff: {res['old']} -> {res['new']} "
        f"(similarity {res['similarity'] * 100:.1f}%, +{res['added_count']} / -{res['removed_count']})"
    )
    if not res["unified_diff"]:
        return header + "\nNo differences."
    return header + "\n" + "\n".join(res["unified_diff"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare two CV or cover letter versions.")
    parser.add_argument("old", type=Path, help="Older version (.txt, .tex, .md, or CV IR .json)")
    parser.add_argument("new", type=Path, help="Newer version (.txt, .tex, .md, or CV IR .json)")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    res = diff_lines(_load_lines(args.old), _load_lines(args.new), str(args.old), str(args.new))
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(format_report(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
