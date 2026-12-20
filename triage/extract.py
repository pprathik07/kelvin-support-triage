"""Find service-ticket and order references. Exact matches only, never fuzzy."""

import re

TICKET = re.compile(r"\bSR[\s-]?(\d+)\b", re.IGNORECASE)
ORDER = re.compile(r"\bKH-(\d{5})\b", re.IGNORECASE)


def extract_ticket_ids(text):
    """Return a list of (ticket_id, is_valid), in order of appearance, without duplicates.

    'sr 40133' -> ('SR-40133', True)
    'SR-4011'  -> ('SR-4011', False)   # 4 digits: invalid. Never "corrected" to SR-40112.
    """
    seen = []
    for match in TICKET.finditer(text):
        digits = match.group(1)
        item = ("SR-" + digits, len(digits) == 5)
        if item not in seen:
            seen.append(item)
    return seen


def extract_order_ids(text):
    """'KH-77821' -> ['KH-77821']."""
    out = []
    for match in ORDER.finditer(text):
        oid = "KH-" + match.group(1)
        if oid not in out:
            out.append(oid)
    return out
