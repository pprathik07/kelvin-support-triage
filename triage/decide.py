"""Turn a classified message into an outcome: a draft to approve, a person to route to, or no reply.

Outcomes:
  DRAFT_READY        a factual draft from the ticket record; a person still clicks send
  NEEDS_HUMAN        P1 / P2 / P3, with a reason and a team; sometimes a holding draft
  NO_CUSTOMER_REPLY  not from a customer (supplier invoice, sales pitch)

When the rules are unsure, the message goes to a person.
"""

from collections import Counter
from datetime import datetime, timedelta

from . import templates
from .redact import phone_endings

DRAFT, HUMAN, NO_REPLY = "DRAFT_READY", "NEEDS_HUMAN", "NO_CUSTOMER_REPLY"
THREAD_LIMIT = 3  # this many emails about one ticket means the customer is chasing us


def lookup(ticket_id, tickets):
    return tickets.get(ticket_id)


def group_threads(rows):
    """{thread_key: [message ids]} for rows that share a valid ticket id."""
    groups = {}
    for r in rows:
        groups.setdefault(r["thread_key"], []).append(r["id"])
    return groups


def missed_slot(ticket, received):
    """True if the visit was today and the slot ended before the email arrived."""
    if not ticket or ticket.get("status") != "scheduled" or not ticket.get("slot"):
        return False
    if ticket.get("visit_date") != received.date():
        return False
    end = ticket["slot"].split("-")[1]
    hour, minute = (int(x) for x in end.split(":"))
    slot_end = datetime.combine(received.date(), datetime.min.time(), received.tzinfo).replace(
        hour=hour, minute=minute)
    return received > slot_end


def _result(outcome, priority, route, reason, draft=None, flags=None):
    return {"outcome": outcome, "priority": priority, "route": route,
            "reason": reason, "draft_reply": draft or "", "flags": list(flags or [])}


def decide(row, ticket, thread):
    """row: analysed message (see pipeline.analyse). ticket: record or None. thread: list of ids."""
    cat, received = row["category"], row["received"]
    tid, valid = row["ticket_id"], row["ticket_valid"]
    hinglish = row["hinglish"]
    flags = ["lang:hinglish"] if hinglish else []
    if row["pii_redacted"]:
        flags.append("pii_redacted:" + "+".join(row["pii_redacted"]))
    endings = phone_endings(row["body"])
    phone_note = ""
    if endings:
        where = f"the original email or ticket {tid}" if tid else "the original email"
        phone_note = (f" The phone number shown here ends in {endings[0]}; "
                      f"get the full number from {where}.")
    if row.get("conflict"):
        flags.append("visit_at_risk" if row.get("_conflict_kind") == "at_risk" else "data_conflict")

    # 1. Dangerous to auto-answer: always a person, top priority.
    if cat == "safety":
        return _result(HUMAN, "P1", "Service manager",
                       f"Safety risk ({row['why']}). A service manager must contact the customer today "
                       f"({'from the ticket' if tid else 'reply to their email; there is no ticket yet'}).",
                       templates.safety_holding(), flags + ["holding_draft"])
    if cat == "misconduct":
        return _result(HUMAN, "P1", "Service manager",
                       f"Possible technician misconduct ({row['why']}) on {tid or 'unknown ticket'}. "
                       f"Manager to investigate; do not send a template.", flags=flags)
    if cat == "legal_or_repeat_failure":
        return _result(HUMAN, "P1", "Service manager",
                       f"Repeat failure / legal threat ({row['why']}) on {tid or 'unknown ticket'}. "
                       f"Manager to contact the customer.{phone_note}", flags=flags)

    # 2. Customer chasing us, or a visit that was missed.
    if valid and len(thread) >= THREAD_LIMIT:
        return _result(HUMAN, "P1", "Dispatch",
                       f"Customer has written {len(thread)} times about {tid} today "
                       f"({', '.join(thread)}). Contact them from the ticket; send one reply for the whole thread.",
                       flags=flags + ["repeat_contact"])
    if missed_slot(ticket, received):
        return _result(HUMAN, "P1", "Dispatch",
                       f"Visit for {tid} was today, {ticket['slot']}, and the slot had ended when the "
                       f"customer wrote. Likely missed visit.", flags=flags + ["missed_slot"])
    if valid and row.get("conflict"):
        if row.get("_conflict_kind") == "at_risk":
            return _result(HUMAN, "P2", "Dispatch",
                           f"The customer says nobody has come yet, and the visit window for {tid} is still open "
                           f"(ends {ticket['slot'].split('-')[1]}). Check with the technician before replying.",
                           flags=flags)
        return _result(HUMAN, "P2", "Dispatch",
                       f"The customer says the visit didn't happen, but the export says {tid} is scheduled. "
                       f"Check with the technician before replying.", flags=flags)
    others = [t for t in row.get("_all_tickets", []) if t != tid]
    if others:
        return _result(HUMAN, "P2", "Support",
                       f"Mentions more than one ticket ({', '.join([tid] + others)}). Answer each from its own "
                       f"ticket; a template would only cover {tid}.", flags=flags + ["multiple_tickets"])

    # 3. Not from a customer.
    if cat == "vendor_invoice":
        return _result(NO_REPLY, "", "Accounts payable", "Supplier invoice, not a customer. Forward to accounts.",
                       flags=flags)
    if cat == "sales_spam":
        return _result(NO_REPLY, "", "Ignore", "Sales pitch, not a customer.", flags=flags)

    # 4. Needs data or an action we don't have.
    if cat == "refund":
        ref = ", ".join(row["order_ids"]) or "no order number"
        return _result(HUMAN, "P2", "Refunds",
                       f"Refund question ({ref}). No refund or order data was shared with us, so we can't answer it.",
                       flags=flags)
    if cat == "pii_documents":
        return _result(HUMAN, "P2", "Warranty",
                       f"Customer emailed personal documents for {tid or 'a claim'} (masked in this file). "
                       f"Handle the claim; stop asking customers to email Aadhaar.",
                       flags=flags + ["stop_collecting_aadhaar_by_email"])
    if cat == "cancel":
        soon = (ticket and ticket.get("status") == "scheduled" and ticket.get("visit_date")
                and ticket["visit_date"] <= received.date() + timedelta(days=1))
        if soon:
            return _result(HUMAN, "P2", "Dispatch",
                           f"Cancel {tid}: visit is {templates.relative_day(ticket['visit_date'], received.date())}, "
                           f"{templates.format_slot(ticket['slot'])}. Cancel it before a technician is sent. "
                           f"(This tool never changes tickets.)", flags=flags)
        return _result(HUMAN, "P3", "Support",
                       f"Cancel request for {tid or 'unknown ticket'}. (This tool never changes tickets.)", flags=flags)
    if cat == "reschedule":
        soon = (ticket and ticket.get("status") == "scheduled" and ticket.get("visit_date")
                and ticket["visit_date"] <= received.date() + timedelta(days=1))
        when = (f" The current visit is {templates.relative_day(ticket['visit_date'], received.date())}, "
                f"{templates.format_slot(ticket['slot'])}." if soon else "")
        return _result(HUMAN, "P2" if soon else "P3", "Dispatch",
                       f"Asks to move the visit for {tid or 'unknown ticket'} ({row['why']}).{when} "
                       f"Dispatch to agree a new slot. (This tool never changes tickets.)", flags=flags)
    if cat == "new_request":
        return _result(HUMAN, "P3", "Support",
                       "New installation/booking request. There's no installation process in the data we have.",
                       flags=flags)

    # 5. Status questions: the part we can draft safely.
    # A thread gets one reply, written for its latest email (pipeline.run passes the thread's
    # bodies and that email's date). A single email uses its own.
    repeat = valid and len(thread) > 1
    bodies = row.get("_thread_bodies") or [row["body"]]
    reply_date = row.get("_reply_date") or received.date()
    if cat == "status":
        if tid and not valid:
            return _result(DRAFT, "", "Support",
                           f"Ticket number '{tid}' is not 5 digits. Ask the customer to confirm it (not guessed).",
                           templates.invalid_id_reply(tid), flags + ["invalid_ticket_id"])
        if not tid:
            return _result(HUMAN, "P3", "Support", "Status question with no ticket number.", flags=flags)
        if ticket is None:
            return _result(HUMAN, "P2", "Support",
                           f"{tid} is not in the 07:00 export; it may be new. Check the live system "
                           f"(don't tell the customer it doesn't exist).",
                           templates.not_in_export_holding(tid, apologise=repeat),
                           flags + ["holding_draft", "not_in_export"])
        if ticket["status"] == "unassigned":
            return _result(HUMAN, "P2", "Dispatch",
                           f"{tid} has no technician assigned yet. Dispatch to assign; holding reply ready.",
                           templates.unassigned_holding(ticket, hinglish, apologise=repeat), flags + ["holding_draft"])
        yes = templates.ticket_confirms(bodies, ticket, reply_date)
        draft = templates.status_reply(ticket, reply_date, hinglish, apologise=repeat, yes=yes)
        if draft:
            extra = []
            reason = f"{tid} is '{ticket['status']}' in the export; reply filled from the ticket."
            if repeat:
                reason += f" {len(thread)} emails about {tid} ({', '.join(thread)}): send one reply, opening with an apology."
                if row["id"] != thread[0]:
                    extra.append("repeat_contact")
            if yes:
                asked = " ".join(f"\u201c{q}\u201d" for q in templates.yes_no_questions(bodies))
                reason += f" Opens with 'Yes,': the customer asked {asked} and the ticket confirms it."
            return _result(DRAFT, "", "Support", reason, draft, flags + extra)
        return _result(HUMAN, "P2", "Support",
                       f"{tid} status '{ticket['status']}' has no reply template.", flags=flags)

    if tid:
        return _result(HUMAN, "P3", "Support",
                       f"Quotes {tid} but doesn't ask about the visit, so no template fits. A person reads it.",
                       flags=flags)
    return _result(HUMAN, "P3", "Support", "Didn't match any rule; needs a person to read it.", flags=flags)
