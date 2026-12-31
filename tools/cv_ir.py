#!/usr/bin/env python3
"""Structured CV Intermediate Representation (IR) validator and renderer.

Separates verified candidate facts (JSON with optional per-bullet `source`
provenance tags) from presentation so the same CV data can render cleanly to
ATS-friendly plain text or Typst (.typ) without hand-editing layout macros.

Stdlib only.

Usage:
    python tools/cv_ir.py validate cv.json
    python tools/cv_ir.py render cv.json --format typst --out cv.typ
    python tools/cv_ir.py render cv.json --format text
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def validate_ir(data: dict) -> list[str]:
    """Return a list of validation errors (empty when valid)."""
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["IR root must be a JSON object"]

    identity = data.get("identity")
    if not isinstance(identity, dict):
        errors.append("missing or invalid 'identity' object")
    else:
        for key in ("name", "email"):
            val = identity.get(key)
            if not isinstance(val, str) or not val.strip():
                errors.append(f"identity.{key} must be a non-empty string")

    for section in ("experience", "education"):
        items = data.get(section)
        if not isinstance(items, list):
            errors.append(f"'{section}' must be a list")
            continue
        for idx, item in enumerate(items):
            if not isinstance(item, dict):
                errors.append(f"{section}[{idx}] must be an object")
                continue
            bullets = item.get("bullets", [])
            if not isinstance(bullets, list):
                errors.append(f"{section}[{idx}].bullets must be a list")
                continue
            for b_idx, bullet in enumerate(bullets):
                if isinstance(bullet, str):
                    if not bullet.strip():
                        errors.append(f"{section}[{idx}].bullets[{b_idx}] is empty")
                elif isinstance(bullet, dict):
                    text = bullet.get("text")
                    if not isinstance(text, str) or not text.strip():
                        errors.append(f"{section}[{idx}].bullets[{b_idx}].text must be a non-empty string")
                else:
                    errors.append(f"{section}[{idx}].bullets[{b_idx}] must be a string or object")

    return errors


def _bullet_text(bullet: str | dict) -> str:
    return bullet.strip() if isinstance(bullet, str) else bullet["text"].strip()


def _typst_escape(text: str) -> str:
    out = text
    for ch in ("\\", "#", "$", "*", "_", "`", "[", "]", "<", ">", "@"):
        out = out.replace(ch, f"\\{ch}")
    return out


def render_text(data: dict) -> str:
    """Render CV IR as clean, linear ATS-readable plain text."""
    ident = data["identity"]
    lines = [ident["name"].strip()]
    contact = [
        v.strip()
        for k in ("location", "phone", "email", "linkedin", "github")
        if isinstance((v := ident.get(k)), str) and v.strip()
    ]
    if contact:
        lines.append(" | ".join(contact))
    lines.append("")

    summary = data.get("summary", "").strip()
    if summary:
        lines.extend(["SUMMARY", summary, ""])

    skills = data.get("skills") or {}
    if isinstance(skills, dict) and skills:
        lines.append("SKILLS")
        for category, items in skills.items():
            joined = ", ".join(items) if isinstance(items, list) else str(items)
            lines.append(f"- {category}: {joined}")
        lines.append("")

    if data.get("experience"):
        lines.append("EXPERIENCE")
        for role in data["experience"]:
            header = f"{role.get('title', '')} — {role.get('company', '')}"
            meta = " | ".join(x for x in (role.get("location", ""), role.get("dates", "")) if x)
            lines.append(header.strip(" —"))
            if meta:
                lines.append(meta)
            for b in role.get("bullets", []):
                lines.append(f"  - {_bullet_text(b)}")
            lines.append("")

    if data.get("education"):
        lines.append("EDUCATION")
        for edu in data["education"]:
            degree = edu.get("degree", "")
            inst = edu.get("institution", "")
            dates = edu.get("dates", "")
            lines.append(f"{degree} — {inst} ({dates})".strip())
            for b in edu.get("bullets", []):
                lines.append(f"  - {_bullet_text(b)}")
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def render_typst(data: dict) -> str:
    """Render CV IR as a self-contained Typst document."""
    ident = data["identity"]
    contact_parts = [
        _typst_escape(v.strip())
        for k in ("location", "phone", "email", "linkedin", "github")
        if isinstance((v := ident.get(k)), str) and v.strip()
    ]
    lines = [
        '#set page(paper: "a4", margin: (x: 1.8cm, y: 1.6cm))',
        '#set text(size: 10pt)',
        '#set par(leading: 0.55em)',
        "",
        f"= {_typst_escape(ident['name'].strip())}",
    ]
    if contact_parts:
        lines.append(" | ".join(contact_parts))
    lines.append("")

    summary = data.get("summary", "").strip()
    if summary:
        lines.extend(["== Summary", _typst_escape(summary), ""])

    skills = data.get("skills") or {}
    if isinstance(skills, dict) and skills:
        lines.append("== Skills")
        for category, items in skills.items():
            joined = ", ".join(items) if isinstance(items, list) else str(items)
            lines.append(f"- *{_typst_escape(str(category))}:* {_typst_escape(joined)}")
        lines.append("")

    if data.get("experience"):
        lines.append("== Experience")
        for role in data["experience"]:
            title = _typst_escape(role.get("title", ""))
            company = _typst_escape(role.get("company", ""))
            dates = _typst_escape(role.get("dates", ""))
            lines.append(f"*{title}*, {company} #h(1fr) _{dates}_")
            for b in role.get("bullets", []):
                lines.append(f"- {_typst_escape(_bullet_text(b))}")
            lines.append("")

    if data.get("education"):
        lines.append("== Education")
        for edu in data["education"]:
            degree = _typst_escape(edu.get("degree", ""))
            inst = _typst_escape(edu.get("institution", ""))
            dates = _typst_escape(edu.get("dates", ""))
            lines.append(f"*{degree}*, {inst} #h(1fr) _{dates}_")
            for b in edu.get("bullets", []):
                lines.append(f"- {_typst_escape(_bullet_text(b))}")
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate and render structured CV IR JSON.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate", help="Validate a CV IR JSON file")
    p_val.add_argument("input", type=Path)

    p_ren = sub.add_parser("render", help="Render a CV IR JSON file")
    p_ren.add_argument("input", type=Path)
    p_ren.add_argument("--format", choices=("text", "typst"), default="text")
    p_ren.add_argument("--out", type=Path, default=None)

    args = parser.parse_args(argv)
    data = json.loads(args.input.read_text(encoding="utf-8"))
    errors = validate_ir(data)
    if errors:
        for err in errors:
            print(f"error: {err}", file=sys.stderr)
        return 1

    if args.command == "validate":
        print("cv_ir: OK")
        return 0

    rendered = render_typst(data) if args.format == "typst" else render_text(data)
    if args.out is not None:
        args.out.write_text(rendered, encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
