#!/usr/bin/env python3
"""Deterministic eval runner for posting_guard fixture cases.

Runs the synthetic cases in tests/test_eval_fixtures.py and outputs a
comparable pass/fail JSON or text report (with per-case latency in ms) so
you can track regressions across changes to tools/posting_guard.py.

Stdlib only.

Usage:
    python tools/eval_runner.py
    python tools/eval_runner.py --json
    python tools/eval_runner.py --out eval_report.json
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import posting_guard  # noqa: E402
from tests import test_eval_fixtures  # noqa: E402


def run_evals(cases: list[dict] | None = None) -> dict:
    selected = cases if cases is not None else test_eval_fixtures.EVAL_CASES
    results: list[dict] = []
    passed = 0

    for case in selected:
        t0 = time.perf_counter()
        cleaned, findings = posting_guard.guard(case["raw"], case["mode"])
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 3)

        failures: list[str] = []
        has_warn = "⚠" in findings["verdict"]
        if has_warn != case["expect_warn"]:
            failures.append(f"verdict warn={has_warn} (expected {case['expect_warn']})")
        for snippet in case.get("must_contain", []):
            if snippet not in cleaned:
                failures.append(f"missing expected text: {snippet!r}")
        for banned in case.get("must_not_contain", []):
            if banned in cleaned:
                failures.append(f"banned text leaked: {banned!r}")
        if "expect_hidden_url" in case and case["expect_hidden_url"] not in findings.get("hidden_urls", []):
            failures.append(f"hidden URL missing: {case['expect_hidden_url']!r}")

        ok = not failures
        if ok:
            passed += 1
        results.append({
            "id": case["id"],
            "mode": case["mode"],
            "passed": ok,
            "elapsed_ms": elapsed_ms,
            "verdict": findings["verdict"],
            "failures": failures,
        })

    total = len(results)
    return {
        "total": total,
        "passed": passed,
        "failed": total - passed,
        "pass_rate": round(passed / total, 4) if total else 0.0,
        "results": results,
    }


def format_report(report: dict) -> str:
    lines = [
        f"Eval Report: {report['passed']}/{report['total']} passed ({report['pass_rate'] * 100:.0f}%)",
        "",
    ]
    for r in report["results"]:
        tag = "[PASS]" if r["passed"] else "[FAIL]"
        lines.append(f"  {tag} {r['id']} ({r['elapsed_ms']} ms)")
        for f in r["failures"]:
            lines.append(f"         -> {f}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run posting_guard synthetic eval fixtures.")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    parser.add_argument("--out", type=Path, default=None, help="Write JSON report to this file")
    args = parser.parse_args(argv)

    report = run_evals()
    if args.out is not None:
        args.out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(format_report(report))
    return 0 if report["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
