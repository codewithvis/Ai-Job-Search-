#!/usr/bin/env python3
"""Zero-dependency environment preflight checker for ai-job-search.

Checks Python version, optional Python packages, CLI tools (LaTeX, Poppler,
Bun, Git), and workspace readiness (profile placeholder status, documents/,
installed portal CLIs under .agents/skills/).

Stdlib only. Never modifies files or permissions.

Usage:
    python tools/doctor.py
    python tools/doctor.py --json
    python tools/doctor.py --root path/to/repo
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import platform
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

OPTIONAL_PACKAGES = [
    ("pypdf", "ATS PDF text-layer extraction (verify_pdf.py)", "pip install pypdf"),
    ("yaml", "Linting SKILL.md frontmatter (lint_skills.py)", "pip install pyyaml"),
    ("openpyxl", "Converting Excel salary exports (convert_salary_excel.py)", "pip install openpyxl"),
]

CLI_TOOLS = [
    ("lualatex", "Compiling CVs (cv/*.tex)", "Install TinyTeX or Basic MiKTeX"),
    ("xelatex", "Compiling cover letters (cover_letters/*.tex)", "Install TinyTeX or Basic MiKTeX"),
    ("pdftotext", "Fallback PDF text extraction (Poppler)", "Install poppler-utils / choco install poppler / brew install poppler"),
    ("bun", "Running job portal CLI skills under .agents/skills/", "Install Bun from https://bun.sh"),
    ("git", "Tracking updates and contributing PRs", "Install Git from https://git-scm.com"),
]


def _check_python() -> dict:
    ver = sys.version_info
    ok = (ver.major, ver.minor) >= (3, 10)
    return {
        "name": "python",
        "kind": "runtime",
        "status": "ok" if ok else "error",
        "detail": f"{ver.major}.{ver.minor}.{ver.micro} ({platform.system()})",
        "hint": "" if ok else "Python 3.10+ is required.",
    }


def _check_package(module: str, purpose: str, install_hint: str) -> dict:
    found = importlib.util.find_spec(module) is not None
    return {
        "name": module,
        "kind": "python_package",
        "status": "ok" if found else "missing",
        "detail": purpose,
        "hint": "" if found else install_hint,
    }


def _check_cli(cmd: str, purpose: str, install_hint: str) -> dict:
    path = shutil.which(cmd)
    return {
        "name": cmd,
        "kind": "cli",
        "status": "ok" if path else "missing",
        "detail": f"{purpose} ({path})" if path else purpose,
        "hint": "" if path else install_hint,
    }


def _check_repo_readiness(root: Path) -> list[dict]:
    checks: list[dict] = []

    git_present = (root / ".git").exists()
    checks.append({
        "name": "git_repo",
        "kind": "workspace",
        "status": "ok" if git_present else "warning",
        "detail": "Git repository detected" if git_present else "No .git directory (ZIP download or non-git copy)",
        "hint": "" if git_present else "Clone via git/GitHub to pull upstream updates or open PRs.",
    })

    claude_md = root / "CLAUDE.md"
    if claude_md.is_file():
        text = claude_md.read_text(encoding="utf-8")
        placeholder = "[YOUR_NAME]" in text
        checks.append({
            "name": "profile_setup",
            "kind": "workspace",
            "status": "warning" if placeholder else "ok",
            "detail": (
                "CLAUDE.md still contains [YOUR_NAME] placeholder"
                if placeholder
                else "CLAUDE.md appears personalized"
            ),
            "hint": "Run /setup to populate your profile." if placeholder else "",
        })
    else:
        checks.append({
            "name": "profile_setup",
            "kind": "workspace",
            "status": "error",
            "detail": "CLAUDE.md not found",
            "hint": "Restore CLAUDE.md from the template repository.",
        })

    docs_dir = root / "documents"
    doc_files: list[Path] = []
    if docs_dir.is_dir():
        for dirpath, _, filenames in os.walk(docs_dir):
            for fname in filenames:
                if fname == ".gitkeep":
                    continue
                rel = Path(dirpath, fname).relative_to(docs_dir)
                if rel.as_posix() == "README.md":
                    continue
                doc_files.append(rel)
    checks.append({
        "name": "documents",
        "kind": "workspace",
        "status": "ok" if doc_files else "warning",
        "detail": f"{len(doc_files)} document file(s) found" if doc_files else "No source documents added yet",
        "hint": "" if doc_files else "Drop your CV/LinkedIn PDFs into documents/ before running /setup.",
    })

    skills_dir = root / ".agents" / "skills"
    portals = sorted(skills_dir.glob("*/SKILL.md")) if skills_dir.is_dir() else []
    checks.append({
        "name": "portal_skills",
        "kind": "workspace",
        "status": "ok" if portals else "warning",
        "detail": f"{len(portals)} portal skill(s) installed" if portals else "No portal CLIs installed (WebSearch fallback)",
        "hint": "" if portals else "Optional: copy portal CLIs from community-portals or run /add-portal.",
    })

    return checks


def run_checks(root: Path = ROOT) -> dict:
    checks: list[dict] = [_check_python()]
    for mod, purpose, hint in OPTIONAL_PACKAGES:
        checks.append(_check_package(mod, purpose, hint))
    for cmd, purpose, hint in CLI_TOOLS:
        checks.append(_check_cli(cmd, purpose, hint))
    checks.extend(_check_repo_readiness(root))

    summary = {
        "ok": sum(1 for c in checks if c["status"] == "ok"),
        "warning": sum(1 for c in checks if c["status"] == "warning"),
        "missing": sum(1 for c in checks if c["status"] == "missing"),
        "error": sum(1 for c in checks if c["status"] == "error"),
    }
    return {"root": str(root), "checks": checks, "summary": summary}


def format_report(report: dict) -> str:
    labels = {
        "ok": "[OK]  ",
        "warning": "[WARN]",
        "missing": "[MISS]",
        "error": "[ERR] ",
    }
    lines = [f"ai-job-search doctor ({report['root']})", ""]
    for c in report["checks"]:
        lines.append(f"  {labels[c['status']]} {c['name']}: {c['detail']}")
        if c["hint"]:
            lines.append(f"         -> {c['hint']}")
    s = report["summary"]
    lines.append("")
    lines.append(
        f"Summary: {s['ok']} ok, {s['missing']} missing, {s['warning']} warning, {s['error']} error"
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check local environment and workspace readiness.")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository root to inspect")
    args = parser.parse_args(argv)

    report = run_checks(args.root.resolve())
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(format_report(report))
    return 1 if report["summary"]["error"] > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
