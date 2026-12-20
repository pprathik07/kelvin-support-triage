# kelvin-support-triage

Sorts a support inbox, drafts replies from ticket data only, and sends every risky email to a person. **Nothing is ever sent automatically.**

![The review page: urgent cases first, with the reason, the source and a data-conflict line on each card](docs/review-page.png)

Live review page: <https://pprathik07.github.io/kelvin-support-triage/out/review.html>

## Run it
```
python run.py
```
Python 3.10+, standard library only: no installs and no API key. It writes `out/review.html` (the team's work screen, one static file you can double-click), `out/triage.json` and `out/triage.csv` (one row per email), and `out/review.md`. A sample run is committed in `out/`.

## Result on the sample
**24 emails → 4 urgent cases, 7 need a person, 8 replies ready, 2 no reply.** Emails about the same ticket form one case, so that's 21 cases. Three of the "need a person" cases also get a holding reply to approve.

## What it caught that auto-reply would have missed
- **A burning microwave (m11).** It goes to a service manager today. The only reply allowed says keep it unplugged, don't use it, and a service manager will contact you today. Approve stays locked until someone ticks "I've read this is a safety case".
- **A technician asking for ₹500 in cash (m20).** It goes to a manager, never to a template.
- **SR-40112: three emails, and the export says "scheduled" while the customer says "Still nobody."** Both sides are shown as a data conflict, instead of replying "your visit is scheduled".
- **A full Aadhaar number in an email (m08).** It's masked before anything reads it, and flagged so technicians stop asking for it by email.

## How it decides
1. **Redact** Aadhaar and phone numbers first. Phones keep only the last 4 digits. Nothing raw reaches any output.
2. **Extract** ticket IDs: `SR-` plus exactly 5 digits, or the ID is invalid. `SR-4011` is never "corrected" to `SR-40112`.
3. **Look up** the ticket in the export. Dates, slots and products in replies come only from this record, filled into a template.
4. **Classify** with ordered rules (safety, misconduct, legal/repeat failure, invoice, sales, refund, cancel, documents, new request, status). The keywords live in [`triage/rules.json`](triage/rules.json), so the client can edit them.
5. **Decide**, grouping emails by ticket: a draft to approve, a person (P1–P3, with a team and a reason), or no reply.

The full rules and the expected result for all 24 emails are in [`docs/SPEC.md`](docs/SPEC.md).

## Tests
```
python -m unittest discover -s tests -v
```
61 tests guard what matters most:
- **No invented dates.** Every date and slot in a draft matches the ticket. "Tomorrow" is relative to the email. "Yes," appears only when the ticket confirms the day the customer asked about.
- **No PII in the output.** The Aadhaar number and full phone number appear in no output file. I checked that this test fails when redaction is switched off.
- **Risky emails reach a person.** Safety, misconduct, legal threats and repeat contacts are P1 with nothing ready to send.
- **The golden table.** All 24 emails match the expected results in [`docs/SPEC.md`](docs/SPEC.md).

The tests also cover the review page (counts add up, the safety lock holds, no raw numbers) and a 1,800-email run. They write to a temp folder and never read the committed `out/`. [GitHub Actions](.github/workflows/tests.yml) runs them on Python 3.10, the minimum version, on every push; locally they pass on 3.12 and 3.14.

## Decisions and trade-offs
- **Rules, not a model.** Every decision has a reason a person can check, the same input always gives the same output, and it costs nothing to run. The price is that new phrasings need new keywords; anything the rules can't place goes to a person. A model could later suggest categories or wording from redacted text behind a `--llm` flag, but it would never supply dates.
- **No server, no database.** The review page is one static HTML file, and decisions download as a CSV. At about 260 emails a day, a server would add ways to fail and give nothing back. In production the same logic runs per email through `triage_message()`, and drafts land in the helpdesk the team already uses.
- **Drafts, not auto-send.** The client asked for auto-replies by Monday. The data shows why not yet: a safety risk, a cash demand, a legal threat, a ticket missing from the export, and a visit the export says is on while the customer says nobody came. Approving is one click, and the page records every edit, which is the evidence for turning auto-send on later.
- **m13 is P2, not P3.** The cancelled visit is the next afternoon, so waiting sends a technician out for nothing. I changed the expected table on purpose, before writing tests.

## Going live
- **Volume:** 1,800 emails a week is about 260 a day. `python run.py --bench 1800` triages 1,800 synthetic emails in 0.1–0.25 s on a laptop, so people are the bottleneck, not compute.
- **Cost:** rules cost about ₹0. With a model it would be `emails × (input tokens × input price + output tokens × output price)`, roughly 600–1,000 input and 150 output tokens per redacted email.
- **Rollout:** week 1 runs side by side with the team. Week 2, the team approves or edits drafts and the edit rate is tracked. Auto-send comes later, for status replies only, once they're approved unchanged above an agreed rate. Safety, conduct, legal, refunds and repeat contacts are never auto-sent.
- **Senders:** share ticket details only when the sender's email matches the ticket's customer. The export has no sender field today, so this comes first.

## What I'd change with more time
- **A live ticket API plus the sender check**, instead of a 07:00 export. Today a draft would share visit details with anyone who quotes a ticket number.
- **A split-pane layout** (queue on the left, open case on the right) for agents working through hundreds of cases. A single list is fine for 21.

## How I used Codex
I planned with an AI assistant first. I read the brief and the data, listed where the data contradicts the request, and wrote [`docs/SPEC.md`](docs/SPEC.md) (rules, a decision table, the expected result for every email) and [`AGENTS.md`](AGENTS.md) (non-negotiables). Then I directed Codex from those files: the pipeline, tests, the review page, and later rounds of usability fixes.

**What I rejected:**
- Auto-send.
- Sending raw emails to a model.
- Fuzzy ticket-ID matching.
- A "show raw text" toggle on the page: a static file can't gate it, and it would break the PII guarantee.
- Undo and a disabled download button: approving sends nothing, so undo is a second click.
- A green "Matched" chip next to a red conflict. It's now a grey "Ticket found".
- Editing the expected table to make tests pass.

**What I caught and fixed:**
- The spec's own rule order filed m08, a customer's Aadhaar email, as a supplier invoice.
- "booked" was matching *book*.
- Excel garbled ₹, so the CSVs now carry a BOM.
- `run.py` failed outside its own folder.
- Keyboard shortcuts ignored the case you had clicked.

## Where I stopped
Done: the pipeline, the review page, editable rules, `--bench`, 61 tests and the [client note](CLIENT_NOTE.md). Not done: the `--llm` mode and a screen recording.
