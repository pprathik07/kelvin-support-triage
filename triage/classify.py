"""Rule-based categories, checked in a fixed priority order. The first rule that matches wins.

The keywords live in rules.json so the client's team can add words (e.g. "short circuit")
without a developer. The order and the extra conditions below stay in code. See docs/SPEC.md.

Order matters: a message that mentions both a burning smell and a ticket number is a
safety issue first, a status question second.
"""

import json
import os
import re

RULES_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rules.json")


def _compile(words):
    """['extra money', 'cash'] -> whole-word, case-insensitive regex. Spaces match any whitespace."""
    parts = [re.escape(w.strip()).replace(r"\ ", r"\s+") for w in words if w.strip()]
    if not parts:
        return re.compile(r"(?!x)x")  # matches nothing
    # Longest first, so 'smelling' wins over 'smell'.
    parts.sort(key=len, reverse=True)
    return re.compile(r"\b(?:" + "|".join(parts) + r")\b", re.IGNORECASE)


def load_rules(path=RULES_PATH):
    """Read rules.json -> {name: compiled regex}."""
    with open(path, encoding="utf-8-sig") as f:
        raw = json.load(f)
    return {name: _compile(words) for name, words in raw.items() if not name.startswith("_")}


DEFAULT_RULES = load_rules()


def _hits(pattern, text):
    """All distinct matches, lower-cased, in order: ['rude', 'cash', 'behaviour']."""
    out = []
    for m in pattern.finditer(text):
        word = m.group(0).lower()
        if word not in out:
            out.append(word)
    return out


def is_hinglish(text, rules=None):
    return bool((rules or DEFAULT_RULES)["hinglish"].search(text))


def classify(text, ticket_refs, order_ids, ticket, pii_found, rules=None):
    """Return (category, why).

    text        redacted subject + body
    ticket_refs [(ticket_id, is_valid), ...] from extract_ticket_ids
    order_ids   ['KH-77821', ...]
    ticket      the looked-up ticket record for the first valid reference, or None
    pii_found   ['aadhaar', 'phone'] from redact
    rules       compiled rules (default: triage/rules.json)
    """
    r = rules or DEFAULT_RULES
    has_ref = bool(ticket_refs or order_ids)

    for category, key in (("safety", "safety"), ("misconduct", "misconduct"),  # always before anything else
                          ("legal_or_repeat_failure", "legal")):
        hits = _hits(r[key], text)
        if hits:
            return category, "mentions " + ", ".join(f"'{h}'" for h in hits)
    if ticket and ticket.get("status") == "closed" and r["repeat_failure"].search(text):
        return "legal_or_repeat_failure", "says 'again' about a ticket marked closed"
    if not has_ref and r["invoice"].search(text) and r["invoice_context"].search(text):
        return "vendor_invoice", "supplier invoice / payment reminder, no customer ticket"
    m = r["sales"].search(text)
    if m:
        return "sales_spam", f"sales pitch ('{m.group(0)}')"
    if r["refund"].search(text) or order_ids:
        return "refund", "asks about a refund" + (f" for {order_ids[0]}" if order_ids else "")
    if r["cancel"].search(text):
        return "cancel", "asks to cancel"
    m = r["reschedule"].search(text)
    if m:
        return "reschedule", f"mentions '{m.group(0).lower()}'"
    if "aadhaar" in pii_found or r["documents"].search(text):
        return "pii_documents", "sends personal documents" + (" (Aadhaar number found)" if "aadhaar" in pii_found else "")
    if not ticket_refs and r["new_request"].search(text):
        return "new_request", "asks for a new installation/booking"
    # A ticket number alone doesn't make a status question ("AC caught flames, SR-40087"):
    # it needs a status word, or the customer saying nobody came. Anything else goes to a person.
    if r["status"].search(text) or r["no_show"].search(text):
        return "status", "asks about a service visit"
    return "other", "no rule matched" + (" (has a ticket number but no status question)" if ticket_refs else "")
