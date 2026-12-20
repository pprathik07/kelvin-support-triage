"""Reply templates. Every fact (product, date, slot, status) is filled from the ticket record.

Nothing here guesses or rephrases a fact. "today" / "tomorrow" are relative to the date
the customer's email was received, not to the day the tool runs.
"""

import re
from datetime import timedelta

SIGN_OFF = "Kelvin Customer Support"
APOLOGY = "Sorry we didn't reply sooner."  # opens every reply to a repeat-contact thread

# A yes/no question about a day, e.g. "Is it tomorrow or not?", "is it confirmed for tomorrow?".
# Deliberately narrow: a question with a wh-word ("Can you tell me when...") is not yes/no.
_QUESTION = re.compile(r"[^.!?]*\?")
_YES_NO = re.compile(r"\b(?:is|will|are|does)\s+(?:it|he|she|they|someone|the\s+\w+|my\s+\w+)\b", re.IGNORECASE)
_WH = re.compile(r"\b(?:when|what|which|where|why|how|who)\b", re.IGNORECASE)
_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
_DAY = re.compile(r"\b(today|tomorrow|" + "|".join(_WEEKDAYS) + r")\b", re.IGNORECASE)


def _hour_12(hhmm):
    """'14:00' -> ('2', 'PM'); '10:30' -> ('10:30', 'AM')."""
    hour, minute = (int(x) for x in hhmm.split(":"))
    suffix = "AM" if hour < 12 else "PM"
    h12 = hour % 12 or 12
    text = str(h12) if minute == 0 else f"{h12}:{minute:02d}"
    return text, suffix


def format_slot(slot):
    """'14:00-17:00' -> '2–5 PM'; '10:00-13:00' -> '10 AM–1 PM'."""
    start, end = slot.split("-")
    s, s_suffix = _hour_12(start)
    e, e_suffix = _hour_12(end)
    if s_suffix == e_suffix:
        return f"{s}–{e} {e_suffix}"
    return f"{s} {s_suffix}–{e} {e_suffix}"


def format_date(d):
    """date -> 'Saturday 12 December' (portable: no %-d)."""
    return f"{d.strftime('%A')} {d.day} {d.strftime('%B')}"


def relative_day(visit_date, received_date):
    """'tomorrow, Saturday 12 December' / 'today, Friday 11 December' / 'Sunday 13 December'."""
    if visit_date == received_date:
        return "today, " + format_date(visit_date)
    if visit_date == received_date + timedelta(days=1):
        return "tomorrow, " + format_date(visit_date)
    return format_date(visit_date)


def _product(name):
    """'Water purifier' -> 'water purifier', 'Split AC' -> 'split AC' (for mid-sentence use)."""
    return name[:1].lower() + name[1:]


def _wrap(body, hinglish=False):
    greeting = "Hello," if not hinglish else "Hello!"
    return f"{greeting}\n\n{body}\n\nRegards,\n{SIGN_OFF}"


def _open(apologise, usual):
    """First sentence: the apology for a repeat-contact thread, else the usual thanks."""
    return APOLOGY if apologise else usual


def yes_no_questions(bodies):
    """The customer's own yes/no questions that name a day, e.g. ['Is it tomorrow or not?']."""
    found = []
    for body in bodies:
        for question in _QUESTION.findall(body):
            question = question.strip()
            if _YES_NO.search(question) and not _WH.search(question) and _DAY.search(question):
                found.append(question)
    return found


def asked_days(bodies):
    """Days the customer asks about in yes/no questions: 'Is it tomorrow or not?' -> ['tomorrow']."""
    return [d.lower() for q in yes_no_questions(bodies) for d in _DAY.findall(q)]


def _confirms(day, visit_date, received_date):
    gap = (visit_date - received_date).days
    if day == "today":
        return gap == 0
    if day == "tomorrow":
        return gap == 1
    return 0 <= gap < 7 and visit_date.strftime("%A").lower() == day


def ticket_confirms(bodies, ticket, received_date):
    """True only if the customer asked a yes/no question about a day and the ticket's
    scheduled visit is on every day they asked about. Otherwise the reply just states the date."""
    if not (ticket and ticket.get("status") == "scheduled" and ticket.get("visit_date") and ticket.get("slot")):
        return False
    days = asked_days(bodies)
    return bool(days) and all(_confirms(d, ticket["visit_date"], received_date) for d in days)


def status_reply(ticket, received_date, hinglish=False, apologise=False, yes=False):
    """Draft for a status question about a ticket we found in the export. None if no template fits.

    apologise: the customer has written more than once about this ticket -> open with APOLOGY.
    yes: the customer asked a yes/no question that the ticket confirms -> the answer opens with "Yes,".
    """
    tid, product, status = ticket["ticket"], _product(ticket["product"]), ticket["status"]
    sorry = APOLOGY + " " if apologise else ""

    if status == "scheduled" and ticket.get("visit_date") and ticket.get("slot"):
        when = relative_day(ticket["visit_date"], received_date)
        slot = format_slot(ticket["slot"])
        if hinglish:
            answer = f"your {product} visit" if yes else f"Your {product} visit"
            return _wrap(f"{sorry}{'Yes, ' if yes else ''}{answer} for ticket {tid} is on {when}, {slot} "
                         f"(as of this morning's update). Thank you!", hinglish=True)
        fact = (f"as of this morning's update, the technician visit for your {product} (ticket {tid}) "
                f"is scheduled for {when}, {slot}.")
        if yes:
            opening = f"{sorry}Yes, {fact}"
        else:
            opening = f"{_open(apologise, 'Thank you for writing to us.')} A{fact[1:]}"
        return _wrap(f"{opening}\n\n"
                     f"If this time no longer suits you, just reply to this email and our team will help.")

    if status == "awaiting_part":
        if hinglish:
            return _wrap(f"{sorry}Ticket {tid} ({product}): we are waiting for a spare part. "
                         f"No visit date yet. We will tell you when the part arrives.", hinglish=True)
        return _wrap(
            f"{_open(apologise, 'Thank you for checking in.')} As of this morning's update, the repair for "
            f"your {product} (ticket {tid}) is waiting for a spare part, so there is no visit date yet.\n\n"
            f"We'll write to you with a visit date as soon as the part arrives.")

    if status == "closed" and ticket.get("visit_date"):
        return _wrap(
            f"{_open(apologise, 'Thank you for writing to us.')} As of this morning's update, ticket {tid} "
            f"for your {product} is marked as closed after the visit on {format_date(ticket['visit_date'])}.\n\n"
            f"If the problem is still there, reply to this email and a member of our team will look into it.")

    return None


def invalid_id_reply(raw_id):
    return _wrap(
        f"Thank you for writing to us. The ticket number in your message, \"{raw_id}\", looks "
        f"incomplete: our ticket numbers are \"SR-\" followed by 5 digits.\n\n"
        f"Could you reply with the full ticket number? We'll check the status for you straight away.")


def unassigned_holding(ticket, hinglish=False, apologise=False):
    tid, product = ticket["ticket"], _product(ticket["product"])
    first = _open(apologise, "Sorry for the wait.")
    if hinglish:
        return _wrap(f"{first} Your {product} ticket {tid} is with us, but a technician "
                     f"is not assigned yet. Our team is checking and will send you the visit date soon.",
                     hinglish=True)
    return _wrap(
        f"{first} Your {product} repair (ticket {tid}) is with us, but a technician "
        f"hasn't been assigned yet. Our team is checking this now and will write to you with a visit date.")


def not_in_export_holding(tid, apologise=False):
    first = f"{APOLOGY} Thank you for writing to us again" if apologise else "Thank you for writing to us"
    return _wrap(
        f"{first} about ticket {tid}. We're checking the latest details "
        f"for this request and will reply with your visit information shortly.")


SAFETY_LINES = (
    "Please keep the appliance unplugged.",
    "Please don't use it.",
    "A service manager will contact you today.",
)


def safety_holding():
    """Holding reply for a safety report. It says only these three things, nothing else:
    keep it unplugged, don't use it, a service manager will contact you today."""
    return _wrap("\n".join(SAFETY_LINES))
