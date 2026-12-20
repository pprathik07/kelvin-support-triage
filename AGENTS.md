# AGENTS.md — instructions for Codex (or any AI coding agent)

## Project
A support inbox triage and draft-reply tool for a fictional client (Kelvin Home Appliances). Full behaviour is in `docs/SPEC.md`. Read it before writing code.

## Non-negotiable rules
- **Never auto-send.** The tool only produces drafts and routing decisions for a human to approve.
- **Facts come only from the ticket export.** Dates, slots and statuses in any reply are filled from the ticket record into a template. Never generate them with a model, and never guess them.
- **Never fuzzy-match ticket IDs.** Exactly 5 digits after `SR`, or it's invalid.
- **Redact PII first** (Aadhaar, phone numbers) before classification, logging, output, or any model call.
- **Safety, misconduct, legal threats and repeat contacts always go to a human.** Write a test for each.
- No secrets in the repo. If an LLM is added, it sits behind a `--llm` flag, the key comes from an env var, `.env` is gitignored, and the rules-only path must still work with no key.

## Stack
- Python 3.10+, **standard library only**. Don't add dependencies without asking.
- `review.html` is one static file: inline CSS/JS, no server, no outside libraries or fonts. It never sends anything.
- Every `open()` passes `encoding=` (UTF-8). CSVs are written `utf-8-sig` with `newline=""` so Excel shows ₹.
- Tests use `unittest`.

## Layout
```
run.py                  # entry point: python run.py [--input ...] [--out out/] [--bench N]
triage/
  __init__.py
  load.py               # read JSON (utf-8-sig), parse datetimes (IST)
  redact.py             # redact(text) -> (text, found_types)
  extract.py            # ticket and order ID extraction plus normalisation
  rules.json            # client-editable keywords per category
  classify.py           # rule-based categories, in priority order (docs/SPEC.md)
  decide.py             # outcome, priority, route, reason, source; thread grouping
  templates.py          # reply templates (English + simple Hinglish-friendly)
  pipeline.py           # triage_message() stateless core; run() for a batch
  report.py             # write triage.json, triage.csv, review.md; print summary
  review_html.py        # out/review.html: static work screen (approve/edit/reject/copy, filters)
  bench.py              # --bench N synthetic load test
data/client-inbox.json
tests/
  test_safety_routing.py
  test_no_invented_facts.py
  test_ticket_ids.py
  test_pii.py
  test_golden.py        # full run vs the golden table in docs/SPEC.md
  test_review_html.py
  test_scale_and_rules.py
docs/
  SPEC.md               # rules, decision table, expected result for all 24 emails
  review-page.png       # screenshot for the README
out/                    # generated; commit one run so reviewers can read it without running
.github/workflows/tests.yml  # runs the tests on Python 3.10 on every push
```

## Commands
- Run: `python run.py`
- Test: `python -m unittest discover -s tests -v`

## Style
- Small pure functions. Each decision carries a human-readable `reason` string.
- Keep the code readable for a reviewer in 5 minutes: no clever metaprogramming and no classes where a function will do.
- When unsure about behaviour, follow `docs/SPEC.md`. If the spec is silent, choose the option that sends the message to a human, and note it in the README.
