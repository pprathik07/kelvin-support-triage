"""Glue: redact -> extract -> lookup -> classify for every message, then group threads and decide.

triage_message() is the stateless core: one email in, one decision out. The same function
works for 24 emails in a file or for each email arriving from a live inbox in a worker,
where the thread (earlier emails on the same ticket) would come from the helpdesk.
"""

import re

from .classify import DEFAULT_RULES, classify, is_hinglish
from .decide import decide, group_threads, lookup
from .extract import extract_order_ids, extract_ticket_ids
from .redact import redact
from .templates import format_slot, relative_day

SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def _no_show_sentence(body, rules=None):
    """The customer's own sentence saying nobody came, e.g. 'Still nobody.', or ''."""
    pattern = (rules or DEFAULT_RULES)["no_show"]
    for sentence in SENTENCE_END.split(body):
        if pattern.search(sentence):
            return sentence.strip()
    return ""


def _slot_ended(ticket, received):
    """True once the visit's window is over at the time of the email."""
    if ticket["visit_date"] < received.date():
        return True
    if ticket["visit_date"] > received.date() or not ticket.get("slot"):
        return False
    hour, minute = (int(x) for x in ticket["slot"].split("-")[1].split(":"))
    return (received.hour, received.minute) >= (hour, minute)


def find_conflict(thread_rows):
    """Export says 'scheduled' but the customer says nobody came -> (kind, one line showing both sides).

    kind is 'conflict' once the visit window has ended (the two sources really disagree), or
    'at_risk' while the window is still open (nobody has come *yet*; the visit may still happen).
    A visit due on a later day can't have been missed, so it gives ('', ''). Quotes the latest such email.
    """
    for r in sorted(thread_rows, key=lambda r: r["received"], reverse=True):
        t = r["_ticket"]
        if not (t and t.get("status") == "scheduled" and t.get("visit_date") and r["_no_show"]):
            continue
        if t["visit_date"] > r["received"].date():
            continue
        ended = _slot_ended(t, r["received"])
        when = relative_day(t["visit_date"], r["received"].date())
        slot = f", {format_slot(t['slot'])}" if t.get("slot") else ""
        window = "" if ended else " (window still open)"
        return ("conflict" if ended else "at_risk",
                f"Ticket export: scheduled for {when}{slot}{window} · "
                f"Customer: \u201c{r['_no_show']}\u201d ({r['id']}, {r['received'].strftime('%H:%M')})")
    return "", ""


def _source(ticket_id, ticket_valid, ticket, orders, export_label):
    """Where the facts on this card come from, so an agent can check them in seconds."""
    if ticket:
        return f"{ticket_id}, ticket export {export_label}"
    if ticket_valid:
        return f"{ticket_id}: not in the {export_label} ticket export"
    if ticket_id:
        return f"{ticket_id}: not a valid ticket number"
    if orders:
        return f"{orders[0]}: no order or refund data was shared"
    return "Email text only (no ticket or order number)"


def _label(exported_at):
    return exported_at.strftime("%H:%M") if exported_at else "07:00"


def analyse(msg, tickets, rules=None, exported_at=None):
    """One message -> a row with redacted text, IDs, ticket and category. No raw text is kept."""
    export_label = _label(exported_at)
    subject, found_s = redact(msg["subject"])
    body, found_b = redact(msg["body"])
    pii = sorted(set(found_s) | set(found_b))
    text = subject + "\n" + body

    refs = extract_ticket_ids(text)
    valid_ids = [t for t, ok in refs if ok]
    ticket_id = valid_ids[0] if valid_ids else (refs[0][0] if refs else "")
    ticket_valid = bool(valid_ids)
    ticket = lookup(ticket_id, tickets) if ticket_valid else None
    orders = extract_order_ids(text)

    category, why = classify(text, refs, orders, ticket, pii, rules)
    thread_key = ticket_id if ticket_valid else (orders[0] if orders else msg["id"])

    return {
        "id": msg["id"],
        "received": msg["received"],
        "subject": subject,
        "body": body,
        "category": category,
        "why": why,
        "ticket_id": ticket_id,
        "ticket_valid": ticket_valid,
        "ticket_status": (ticket["status"] if ticket
                          else "not_in_export" if ticket_valid
                          else "invalid_id" if refs else ""),
        # Ticket facts copied from the export, so the review page can show them without guessing.
        "visit_date": ticket["visit_date"].isoformat() if ticket and ticket.get("visit_date") else "",
        "slot": (ticket.get("slot") or "") if ticket else "",
        "ticket_data_from": exported_at.isoformat() if exported_at else "",
        "order_ids": orders,
        "pii_redacted": pii,
        "hinglish": is_hinglish(text, rules),
        "thread_key": thread_key,
        "source": _source(ticket_id, ticket_valid, ticket, orders, export_label),
        "conflict": "",
        "_ticket": ticket,
        "_all_tickets": list(dict.fromkeys(valid_ids)),  # every distinct valid ticket in the email
        "_no_show": _no_show_sentence(body, rules),
    }


def _finish(analysed, thread):
    row = {k: v for k, v in analysed.items() if not k.startswith("_") and k not in ("why", "hinglish", "ticket_valid")}
    row.update(decide(analysed, analysed["_ticket"], thread))
    row["received"] = analysed["received"].isoformat()
    return row


def triage_message(msg, tickets, thread=None, rules=None, exported_at=None):
    """Stateless core: one email -> one decision row.

    thread: ids of every email on the same ticket, this one included (from the helpdesk).
    Defaults to just this email.
    """
    analysed = analyse(msg, tickets, rules, exported_at)
    analysed["_conflict_kind"], analysed["conflict"] = find_conflict([analysed])
    return _finish(analysed, thread or [msg["id"]])


def run(messages, tickets, rules=None, exported_at=None):
    """Return the list of output rows, one per message, in inbox order. Threads are grouped across the batch.

    exported_at: when the ticket export was taken (datetime). Shown on each card relative to
    the email's own time, never relative to "now".
    """
    rows = [analyse(m, tickets, rules, exported_at) for m in messages]
    threads = group_threads(rows)
    by_thread = {}
    for r in rows:
        by_thread.setdefault(r["thread_key"], []).append(r)
    for members in by_thread.values():
        kind, conflict = find_conflict(members)
        ordered = sorted(members, key=lambda r: r["received"])
        for r in members:
            r["_conflict_kind"], r["conflict"] = kind, conflict
            # One reply per thread: it answers every email and is dated from the latest one.
            r["_thread_bodies"] = [m["body"] for m in ordered]
            r["_reply_date"] = ordered[-1]["received"].date()
    return [_finish(r, threads[r["thread_key"]]) for r in rows]
