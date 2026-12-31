#!/usr/bin/env python3
"""Deterministic claim-level provenance auditor for CV IR JSON files.

Checks that every bullet carries a non-empty `source` tag and flags metrics
(percentages, dollar/euro/pound amounts, multipliers, bare numbers >= 2 digits)
in draft text that do not appear anywhere in the verified CV IR.

Stdlib only.

Usage:
    python tools/audit_claims.py --ir cv.json
    python tools/audit_claims.py --ir cv.json --draft draft_cv.txt
    python tools/audit_claims.py --ir cv.json --draft draft_cv.txt --json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

METRIC_RE = re.compile(
    r"(?:"
    r"[$€£]\s?\d+(?:[.,]\d+)?[kKmMbB+]?"
    r"|\b\d+(?:\.\d+)?%"
    r"|\b\d+(?:\.\d+)?x\b"
    r"|\b\d{2,}(?:[.,]\d+)?\+?"
    r")"
)


def _normalize_metric(token: str) -> str:
    return re.sub(r"\s+", "", token).lower().rstrip("+")


def _extract_metrics(text: str) -> set[str]:
    return {_normalize_metric(m.group(0)) for m in METRIC_RE.finditer(text)}


def _collect_ir_text_and_sources(data: dict) -> tuple[str, list[dict]]:
    chunks: list[str] = []
    unsourced: list[dict] = []

    ident = data.get("identity") or {}
    for val in ident.values():
        if isinstance(val, str):
            chunks.append(val)
    if isinstance(data.get("summary"), str):
        chunks.append(data["summary"])
    for items in (data.get("skills") or {}).values():
        if isinstance(items, list):
            chunks.extend(str(x) for x in items)
        else:
            chunks.append(str(items))

    for section in ("experience", "education"):
        for idx, item in enumerate(data.get(section) or []):
            for k in ("title", "company", "degree", "institution", "dates", "location"):
                if isinstance(item.get(k), str):
                    chunks.append(item[k])
            for b_idx, bullet in enumerate(item.get("bullets") or []):
                if isinstance(bullet, str):
                    chunks.append(bullet)
                    unsourced.append({"section": section, "index": idx, "bullet_index": b_idx, "text": bullet})
                elif isinstance(bullet, dict):
                    text = str(bullet.get("text") or "")
                    chunks.append(text)
                    source = str(bullet.get("source") or "").strip()
                    if not source:
                        unsourced.append({"section": section, "index": idx, "bullet_index": b_idx, "text": text})

    return "\n".join(chunks), unsourced


def audit(ir_data: dict, draft_text: str | None = None) -> dict:
    verified_text, unsourced_bullets = _collect_ir_text_and_sources(ir_data)
    verified_metrics = _extract_metrics(verified_text)

    unverified_metrics: list[str] = []
    if draft_text is not None:
        draft_metrics = _extract_metrics(draft_text)
        unverified_metrics = sorted(draft_metrics - verified_metrics)

    return {
        "unsourced_bullets": unsourced_bullets,
        "verified_metrics_count": len(verified_metrics),
        "unverified_metrics": unverified_metrics,
        "ok": not unsourced_bullets and not unverified_metrics,
    }


def format_report(res: dict) -> str:
    lines = ["Claim Provenance Audit", ""]
    if res["ok"]:
        lines.append(f"[OK] All bullets sourced; {res['verified_metrics_count']} verified metric(s) tracked.")
        return "\n".join(lines)

    if res["unsourced_bullets"]:
        lines.append(f"[WARN] {len(res['unsourced_bullets'])} bullet(s) missing a `source` tag:")
        for b in res["unsourced_bullets"]:
            lines.append(f"  - {b['section']}[{b['index']}].bullets[{b['bullet_index']}]: {b['text'][:80]}")
    if res["unverified_metrics"]:
        lines.append(f"[WARN] {len(res['unverified_metrics'])} metric(s) in draft not found in verified IR:")
        for m in res["unverified_metrics"]:
            lines.append(f"  - {m}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit CV claims and metrics against verified CV IR sources.")
    parser.add_argument("--ir", type=Path, required=True, help="Verified CV IR JSON file")
    parser.add_argument("--draft", type=Path, default=None, help="Optional draft CV/cover letter text to check")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    ir_data = json.loads(args.ir.read_text(encoding="utf-8"))
    draft_text = args.draft.read_text(encoding="utf-8") if args.draft is not None else None
    res = audit(ir_data, draft_text)

    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(format_report(res))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
