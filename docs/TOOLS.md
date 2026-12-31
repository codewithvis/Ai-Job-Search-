# Companion Tools (`tools/`)

These zero-dependency Python (stdlib-only) utilities complement the main agent workflow. None of them modify `.claude/settings.json` permissions or require external packages.

## Environment & QA

| Tool | Purpose | Example |
|---|---|---|
| `tools/doctor.py` | Check Python version, optional packages (`pypdf`, `pyyaml`, `openpyxl`), CLIs (`lualatex`, `xelatex`, `pdftotext`, `bun`, `git`), and workspace readiness. | `python tools/doctor.py` / `--json` |
| `tools/eval_runner.py` | Run the synthetic `posting_guard` eval cases in `tests/test_eval_fixtures.py` with per-case latency (ms). | `python tools/eval_runner.py --json` |
| `tests/fuzz_posting_guard.py` | Mutation fuzzer testing CSS comment splits, HTML entity encoding, zero-width splits, bidi overrides, and Unicode tag smuggling. | `python -m unittest tests.fuzz_posting_guard -v` |

## CV Integrity & Tailoring

| Tool | Purpose | Example |
|---|---|---|
| `tools/cv_ir.py` | Validate a structured JSON CV IR (with optional per-bullet `source` tags) and render ATS-friendly plain text or Typst (`.typ`). | `python tools/cv_ir.py render cv.json --format typst --out cv.typ` |
| `tools/audit_claims.py` | Verify every CV IR bullet has a `source` tag and flag metrics in a draft not present in the verified IR. | `python tools/audit_claims.py --ir cv.json --draft draft_cv.txt` |
| `tools/keyword_gap.py` | Compare a job posting against a CV text layer: exact matches, synonym/stem matches, and honest gaps. | `python tools/keyword_gap.py --posting job.txt --cv cv.txt` |
| `tools/diff_application.py` | Diff two tailored application versions (`.txt`, `.tex`, `.md`, or CV IR `.json`) with similarity score and unified diff. | `python tools/diff_application.py old_cv.json new_cv.json` |

## Pipeline & Calibration

| Tool | Purpose | Example |
|---|---|---|
| `tools/calibrate.py` | Summarize interview conversion rates by channel and sector from `job_search_tracker.csv` and `outcome.md` archives. | `python tools/calibrate.py --min-samples 3` |
| `tools/pipeline_alerts.py` | Report overdue/upcoming deadlines, stale follow-ups, and unsent drafts; export deadlines to offline `.ics`. | `python tools/pipeline_alerts.py --ics deadlines.ics` |

## Running all new tests

```bash
python -W error::ResourceWarning -m unittest \
  tests.test_doctor \
  tests.test_calibrate \
  tests.test_eval_fixtures \
  tests.test_eval_runner \
  tests.test_cv_ir \
  tests.test_audit_claims \
  tests.test_keyword_gap \
  tests.test_diff_application \
  tests.test_pipeline_alerts \
  tests.fuzz_posting_guard
```
