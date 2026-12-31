#!/usr/bin/env python3
"""Compare a job posting against a CV text layer for keyword coverage.

Categorizes extracted posting terms into:
- exact_matches: term appears verbatim (case-insensitive) in the CV
- stem_matches:  simple stem / synonym-group match (tightening candidates)
- gaps:          absent from the CV (honest gaps for /upskill or review)

Stdlib only.

Usage:
    python tools/keyword_gap.py --posting job.txt --cv cv.txt
    python tools/keyword_gap.py --posting job.txt --cv cv.txt --json
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from pathlib import Path

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "by", "can",
    "could", "do", "does", "for", "from", "had", "has", "have", "in", "into",
    "is", "it", "its", "may", "more", "must", "new", "not", "of", "on", "or",
    "our", "out", "over", "per", "should", "such", "that", "the", "their",
    "them", "they", "this", "to", "up", "us", "was", "we", "were", "what",
    "when", "where", "which", "who", "will", "with", "within", "work", "working",
    "years", "year", "you", "your", "experience", "strong", "ability", "role",
    "team", "using", "across", "including", "skills", "knowledge", "required",
    "preferred", "plus", "good", "great", "about", "join", "help", "build",
    "building", "company", "looking", "apply", "position", "job", "all", "also",
    "both", "but", "each", "etc", "how", "if", "like", "make", "many", "most",
    "need", "one", "other", "own", "part", "same", "some", "than", "then",
    "there", "these", "those", "through", "time", "two", "use", "used", "very",
    "well", "while", "would",
}

SYNONYM_GROUPS = [
    {"k8s", "kubernetes"},
    {"postgres", "postgresql"},
    {"js", "javascript"},
    {"ts", "typescript"},
    {"ml", "machine", "sklearn"},
    {"ci", "cd", "cicd", "pipeline", "pipelines"},
    {"gcp", "bigquery"},
    {"aws", "s3", "ec2"},
    {"docker", "containers", "containerized"},
]

TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9+#.\-]{1,}")


def _tokenize(text: str) -> list[str]:
    tokens = []
    for m in TOKEN_RE.finditer(text):
        tok = m.group(0).strip(".-").lower()
        if len(tok) < 2 or tok in STOPWORDS:
            continue
        tokens.append(tok)
    return tokens


def _stem(tok: str) -> str:
    for suffix in ("ing", "tion", "ment", "ness", "ers", "ed", "es", "s"):
        if len(tok) > len(suffix) + 3 and tok.endswith(suffix):
            return tok[: -len(suffix)]
    return tok


def analyze(posting_text: str, cv_text: str, top_n: int = 30) -> dict:
    posting_counts = collections.Counter(_tokenize(posting_text))
    cv_tokens = set(_tokenize(cv_text))
    cv_stems = {_stem(t) for t in cv_tokens}

    exact: list[str] = []
    partial: list[dict] = []
    gaps: list[str] = []

    for term, _count in posting_counts.most_common(top_n):
        if term in cv_tokens:
            exact.append(term)
            continue
        matched_syn = next(
            (sorted(g & cv_tokens)[0] for g in SYNONYM_GROUPS if term in g and (g & cv_tokens)),
            None,
        )
        if matched_syn:
            partial.append({"posting_term": term, "cv_match": matched_syn})
        elif _stem(term) in cv_stems:
            partial.append({"posting_term": term, "cv_match": f"stem:{_stem(term)}"})
        else:
            gaps.append(term)

    total = len(exact) + len(partial) + len(gaps)
    coverage = round(len(exact) / total, 4) if total else 0.0
    return {
        "coverage_exact": coverage,
        "exact_matches": exact,
        "stem_or_synonym_matches": partial,
        "gaps": gaps,
        "total_terms": total,
    }


def format_report(res: dict) -> str:
    lines = [
        "Keyword Gap Report",
        f"- Exact coverage: {res['coverage_exact'] * 100:.0f}% ({len(res['exact_matches'])}/{res['total_terms']})",
        "",
        f"Exact matches ({len(res['exact_matches'])}): " + (", ".join(res["exact_matches"]) or "none"),
    ]
    if res["stem_or_synonym_matches"]:
        pairs = ", ".join(f"{p['posting_term']}~{p['cv_match']}" for p in res["stem_or_synonym_matches"])
        lines.append(f"Synonym/stem matches ({len(res['stem_or_synonym_matches'])}): {pairs}")
    lines.append(f"Gaps ({len(res['gaps'])}): " + (", ".join(res["gaps"]) or "none"))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Analyze keyword coverage between a job posting and a CV.")
    parser.add_argument("--posting", type=Path, required=True, help="Job posting text file")
    parser.add_argument("--cv", type=Path, required=True, help="CV text layer file")
    parser.add_argument("--top", type=int, default=30, help="Number of top posting terms to check")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    res = analyze(
        args.posting.read_text(encoding="utf-8"),
        args.cv.read_text(encoding="utf-8"),
        top_n=max(1, args.top),
    )
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(format_report(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
