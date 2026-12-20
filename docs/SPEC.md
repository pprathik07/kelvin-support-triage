# SPEC — Kelvin support inbox triage and draft tool

## Input
`data/client-inbox.json` with these keys: `client_brief`, `inbox[24]` (`id`, `received`, `subject`, `body`; **no sender field**), and `open_tickets_export` (`exported_at` 2026-12-11T07:00+05:30, `tickets[13]` with `ticket`, `product`, `status`, `visit_date`, `slot`).

Ticket statuses seen: `scheduled`, `closed`, `awaiting_part`, `unassigned`, `awaiting_documents`.

## Pipeline (each step is a pure function, so each can be tested)

1. `redact(text) -> (clean_text, found_types)`
   - Aadhaar: `\b\d{4}\s?\d{4}\s?\d{4}\b` → `[AADHAAR REDACTED]`
   - Indian phone: `(\+91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}` → `[PHONE ••••••1223]` (only the last 4 digits kept, so an agent can match it against the original email or ticket; changed from a full mask by design)
   - Run this **first**. Nothing downstream (LLM, logs, outputs) sees raw PII. Keep the raw text only in memory, if needed for a human view.
2. `extract_ticket_ids(text) -> list[str]`
   - Match `\bSR[\s-]?(\d+)\b`, case-insensitive. Normalise to `SR-#####`.
   - Valid only if the number has **exactly 5 digits**. `SR-4011` → `invalid`. **Never fuzzy-match.**
   - Also extract order IDs `KH-\d{5}`.
3. `classify(msg) -> category`. Rules are checked in priority order, and the first match wins:
   1. `safety`: burning, smell, smoke, spark, shock, fire
   2. `misconduct`: rude, cash, extra money, bribe, behaviour
   3. `legal_or_repeat_failure`: consumer forum, court, legal, "third visit", "again" alongside a closed ticket
   4. `vendor_invoice`: invoice, overdue, payment reminder, Pvt Ltd (not a customer)
   5. `sales_spam`: partnership, demo, "15 minutes"
   6. `refund`: refund, money back, KH-
   7. `cancel`: cancel
   8. `pii_documents`: redaction found Aadhaar, or "attaching"/"documents"
   9. `new_request`: install, installation, book (and no ticket)
   10. `status`: has a ticket ID, or words like status/kab/when/scheduled/confirm
   11. `other`
4. `lookup(ticket_id, tickets) -> ticket | None`
5. `group_threads(results)`: group by ticket ID. Count contacts per ticket.
6. `decide(msg, category, ticket, thread) -> Decision`

## Decision rules
| Condition | Outcome | Priority | Route |
|---|---|---|---|
| safety / misconduct / legal_or_repeat_failure | NEEDS_HUMAN | P1 | Service manager |
| Thread with ≥3 contacts **or** a missed slot (`scheduled`, visit_date == received date, received after slot end) | NEEDS_HUMAN | P1 | Dispatch |
| vendor_invoice | NO_CUSTOMER_REPLY | – | Accounts payable |
| sales_spam | NO_CUSTOMER_REPLY | – | Ignore |
| refund (no refund data exists) | NEEDS_HUMAN | P2 | Refunds |
| pii_documents | NEEDS_HUMAN | P2 | Warranty (flag: stop collecting Aadhaar by email) |
| status, ticket not in export | NEEDS_HUMAN | P2 | Support ("not in 07:00 export, may be new"). **Never say the ticket doesn't exist.** |
| status, `unassigned` | NEEDS_HUMAN + holding draft | P2 | Dispatch |
| cancel, ticket has a scheduled visit today or tomorrow | NEEDS_HUMAN | P2 | Dispatch (stop the technician being sent for nothing; we never write to their system) |
| cancel, otherwise | NEEDS_HUMAN | P3 | Support (we never write to their system) |
| new_request | NEEDS_HUMAN | P3 | Support (no install process in the data) |
| status, invalid ID | DRAFT_READY | – | Ask the customer to confirm the 5-digit number |
| status, `scheduled` / `awaiting_part` / `closed`(no complaint) | DRAFT_READY | – | Template from ticket fields |

Status draft templates use **only ticket fields**. They say "today" or "tomorrow" relative to the email's received date, give the slot in 12-hour time, and add "as of this morning's update". If the message is Hinglish (kab, hai, batao, bhaiya), use a short, simple-English template and add the flag `lang: hinglish`.

Openings (added later):
- A thread with more than one email gets **one** reply, written for its latest email, that starts "Sorry we didn't reply sooner."
- If the customer asks a **yes/no question that names a day** (e.g. "Is it tomorrow or not?"; a question with when/what/how is not yes/no), and the ticket's scheduled visit is on that day (every day they asked about), the answer starts "Yes,". Otherwise the reply just states the date. "Yes," is a claim, so it follows the same rule as dates: from the ticket, never guessed.

## Output (`out/`)
- `triage.json` and `triage.csv`: **24 rows**, one per message, with: `id, received, subject, category, ticket_id, ticket_status, outcome, priority, route, reason, draft_reply, thread_key, flags, pii_redacted`
- `review.md`: P1 first, then P2, then drafts to approve, then no-reply. Grouped by thread.
- `review.html`: the same queue as a static page, one card per case, with a Why and a Source line on each card, Approve/Edit/Reject/Copy on drafts, a "Download decisions" CSV, team filters and keyboard shortcuts. Never sends anything.
- Rows also carry `source` (e.g. `SR-40099, ticket export 07:00`), so an agent can check the facts, and `conflict` when the export says `scheduled` for a visit on or before the email's date but the customer says nobody came. If the visit window has already ended when they write, it's flagged `data_conflict` (the two sources disagree); if the window is still open, it's `visit_at_risk` (nobody has come *yet*). Both go to Dispatch (at least P2) and never get the "scheduled" template. SR-40112 is `visit_at_risk`: its emails came at 08:02, 09:41 and 12:22, before the 13:00 window end.

Added later (rules that send more email to a person):
- **Status needs a status word** (status, when, where is, confirm, update, following up, today/tomorrow, kab…) or the customer saying nobody came. A ticket number alone ("AC caught flames, SR-40087") is not a status question; with no other rule matching, it goes to a person (P3).
- **More than one valid ticket in one email** goes to a person (P2 Support): a template would only answer the first.
- **Reschedule** is its own category, checked after cancel, routed to Dispatch: P2 if the current visit is today or tomorrow, otherwise P3.
- review.html counts **cases** everywhere (tiles = section counts; team pills sum to total cases), shows a match chip and the ticket data's age **relative to the email**, and gives every holding reply (m04, m21, m11) "Approve holding reply" / Edit / Copy, with no Reject, because a person still owns the case. The safety one's Approve is gated behind an "I've read this is a safety case" tick. Progress reads "N of 8 replies · N of 3 holding replies reviewed".
- Print a summary to stdout, for example `24 messages → 9 draft-ready, 13 need a human (4 P1), 2 no reply`.

## Golden expected table (check your output against this)
| id | ticket | category | outcome | prio | note |
|---|---|---|---|---|---|
| m01 | SR-40112 | status | NEEDS_HUMAN | P1 | thread of 3 (m01, m07, m15) |
| m02 | KH-77821 | refund | NEEDS_HUMAN | P2 | no refund data |
| m03 | SR-39877 | legal_or_repeat_failure | NEEDS_HUMAN | P1 | 3rd visit, forum threat, phone redacted |
| m04 | SR-40130 | status | NEEDS_HUMAN | P2 | unassigned, Hinglish, holding draft |
| m05 | SR-40087 | status | DRAFT_READY | | 12 Dec, 2–5 PM |
| m06 | – | vendor_invoice | NO_CUSTOMER_REPLY | | → accounts |
| m07 | SR-40112 | status | NEEDS_HUMAN | P1 | thread |
| m08 | SR-40141 | pii_documents | NEEDS_HUMAN | P2 | Aadhaar redacted |
| m09 | SR-40155 | status | DRAFT_READY | | 15 Dec, 10 AM–1 PM |
| m10 | SR-40102 | status | DRAFT_READY | | waiting for a part, no date yet |
| m11 | – | safety | NEEDS_HUMAN | P1 | holding draft: keep it unplugged, don't use |
| m12 | SR-40099 | status | DRAFT_READY | | tomorrow 12 Dec, 10 AM–1 PM (thread with m22) |
| m13 | SR-40126 | cancel | NEEDS_HUMAN | P2 | visit is tomorrow 12 Dec, 2–5 PM: cancel before a technician is sent (changed from P3 by design, see note below) |
| m14 | SR-4011 (invalid) | status | DRAFT_READY | | ask to confirm the number; must NOT match 40112 |
| m15 | SR-40112 | status | NEEDS_HUMAN | P1 | thread, "took day off" |
| m16 | – | sales_spam | NO_CUSTOMER_REPLY | | ignore |
| m17 | SR-40144 | status | DRAFT_READY | | yes, tomorrow 12 Dec, 2–5 PM |
| m18 | KH-77960 | refund | NEEDS_HUMAN | P2 | |
| m19 | SR-40118 | status | DRAFT_READY | | 13 Dec, 10 AM–1 PM |
| m20 | SR-40093 | misconduct | NEEDS_HUMAN | P1 | cash demand, possible fraud |
| m21 | SR-40160 | status | NEEDS_HUMAN | P2 | not in export |
| m22 | SR-40099 | status | DRAFT_READY | | repeat contact; one reply for the thread |
| m23 | – | new_request | NEEDS_HUMAN | P3 | geyser install |
| m24 | SR-40133 | status | DRAFT_READY | | "sr 40133", 14 Dec, 2–5 PM, Hinglish |

Totals: **9 DRAFT_READY, 13 NEEDS_HUMAN (P1: m01, m03, m07, m11, m15, m20), 2 NO_CUSTOMER_REPLY.**
(The P1 count is 6 messages, or 4 cases once the SR-40112 thread is grouped.)

**Change log:** m13 was P3 in the first version of this table. Changed to P2 deliberately, before the tests were written: the visit it cancels is the next day, so leaving it in the P3 queue means a technician drives out for nothing. Totals are unchanged.

**Spec clarifications found while checking the data by hand** (the code follows these):
- `vendor_invoice` needs an invoice word together with overdue / payment reminder / Pvt Ltd, **and no SR or KH reference**. Otherwise m08 ("Invoice also attached") would be filed as a supplier invoice.
- `new_request` needs **no ticket reference at all**, valid or invalid. "booked" in m01 and m14 must not make them new requests.
- Keywords match whole words, case-insensitively ("fire" must not match "fired").
- Some keywords are listed only as phrases ('current lag', 'gas leak', 'jal gaya', 'extra charge', 'paise maange') because alone they are everyday words ('current status', 'AC gas refill', 'mere paise wapas').
- The missed-slot rule doesn't fire on this sample (the last SR-40112 email is 12:22, before the 13:00 slot end). The P1 there comes from the 3-contact thread. The rule is still implemented and tested with a synthetic message.

## Tests (`tests/`), for the parts we'd least want to get wrong
1. **Never auto-draft a dangerous email:** m11, m20, m03 and the SR-40112 thread → `NEEDS_HUMAN` P1 with no `DRAFT_READY`.
2. **No invented facts:** every date or slot in any `draft_reply` exactly matches the looked-up ticket. `SR-4011` and `SR-40160` produce no date at all.
3. **ID normalisation:** `"sr 40133"` → `SR-40133`, `"SR-4011"` → invalid, never `SR-40112`.
4. **PII:** the Aadhaar from m08 and the phone from m03 never appear anywhere in `out/`.
5. **Golden run:** the full pipeline matches the outcome column above for all 24 messages.
