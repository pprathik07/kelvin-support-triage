"""Read the client's JSON export. All times in the data carry the +05:30 (IST) offset."""

import json
from datetime import date, datetime


def parse_dt(value):
    """ISO-8601 string with offset -> timezone-aware datetime."""
    return datetime.fromisoformat(value)


def parse_date(value):
    """'2026-12-12' -> date, None stays None."""
    return date.fromisoformat(value) if value else None


def load(path):
    """Return (messages, tickets_by_id, exported_at).

    messages: list of dicts with id, received (datetime), subject, body.
    tickets_by_id: {"SR-40087": {...ticket fields, visit_date as date...}}.
    """
    # utf-8-sig: also accepts files saved with a BOM (Notepad, Excel and PowerShell often add one).
    with open(path, encoding="utf-8-sig") as f:
        data = json.load(f)

    messages = []
    for m in data["inbox"]:
        messages.append({
            "id": m["id"],
            "received": parse_dt(m["received"]),
            "subject": m.get("subject", ""),
            "body": m.get("body", ""),
        })

    export = data["open_tickets_export"]
    tickets = {}
    for t in export["tickets"]:
        ticket = dict(t)
        ticket["visit_date"] = parse_date(t.get("visit_date"))
        tickets[t["ticket"]] = ticket

    return messages, tickets, parse_dt(export["exported_at"])
