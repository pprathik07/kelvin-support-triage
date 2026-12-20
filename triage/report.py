"""Write triage.json, triage.csv, review.md and review.html, and build the one-line summary.

All files are written as UTF-8 (the data has ₹ and en dashes; Windows' default encoding would garble them).
"""

import csv
import json
import os

from .review_html import write_review_html

COLUMNS = ["id", "received", "subject", "category", "ticket_id", "ticket_status", "outcome",
           "priority", "route", "reason", "source", "conflict", "draft_reply", "thread_key", "flags", "pii_redacted", "body"]

SECTIONS = [
    ("P1: urgent, contact today", lambda r: r["outcome"] == "NEEDS_HUMAN" and r["priority"] == "P1"),
    ("P2: needs a person today", lambda r: r["outcome"] == "NEEDS_HUMAN" and r["priority"] == "P2"),
    ("P3: needs a person", lambda r: r["outcome"] == "NEEDS_HUMAN" and r["priority"] == "P3"),
    ("Drafts to approve", lambda r: r["outcome"] == "DRAFT_READY"),
    ("No customer reply", lambda r: r["outcome"] == "NO_CUSTOMER_REPLY"),
]
NOTICE = ("Nothing has been sent. Aadhaar and phone numbers are masked. "
          "Ticket facts are from the 07:00 ticket export and may have changed since.")


def summary(rows):
    n = len(rows)
    drafts = sum(r["outcome"] == "DRAFT_READY" for r in rows)
    human = [r for r in rows if r["outcome"] == "NEEDS_HUMAN"]
    no_reply = sum(r["outcome"] == "NO_CUSTOMER_REPLY" for r in rows)
    p1 = [r for r in human if r["priority"] == "P1"]
    p1_cases = len({r["thread_key"] for r in p1})
    return (f"{n} messages -> {drafts} draft-ready, {len(human)} need a human "
            f"({len(p1)} urgent P1 emails across {p1_cases} cases), {no_reply} no customer reply")


def write_json(rows, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)


def write_csv(rows, path):
    # utf-8-sig (UTF-8 with a BOM) so Excel shows ₹ correctly instead of "â‚¹".
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        for r in rows:
            flat = dict(r)
            flat["flags"] = "; ".join(r["flags"])
            flat["pii_redacted"] = "; ".join(r["pii_redacted"])
            w.writerow({k: flat.get(k, "") for k in COLUMNS})


def _quote(text):
    return "\n".join("> " + line if line else ">" for line in text.splitlines())


def thread_blocks(rows):
    """Group rows by thread_key, keeping the order of each thread's first email."""
    blocks = {}
    for r in rows:
        blocks.setdefault(r["thread_key"], []).append(r)
    return list(blocks.values())


def _render_block(block):
    lines = []
    first = block[0]
    if len(block) > 1:
        ids = ", ".join(r["id"] for r in block)
        lines.append(f"### Thread {first['thread_key']}: {len(block)} emails ({ids})")
    for r in block:
        prio = f" · {r['priority']}" if r["priority"] else ""
        head = "####" if len(block) > 1 else "###"
        lines.append(f"{head} {r['id']} · {r['subject']}{prio} → {r['route']}")
        meta = f"Received {r['received'][11:16]} · {r['category']}"
        if r["ticket_id"]:
            meta += f" · {r['ticket_id']} ({r['ticket_status'] or 'n/a'})"
        lines.append(meta)
        lines.append("")
        lines.append(_quote(r["body"]))
        lines.append("")
        lines.append(f"**Why:** {r['reason']}")
        lines.append(f"**Source:** {r['source']}")
        if r.get("conflict"):
            label = "Visit at risk" if "visit_at_risk" in r["flags"] else "Data conflict"
            lines.append(f"**{label}:** {r['conflict']}")
        if r["flags"]:
            lines.append(f"**Flags:** {', '.join(r['flags'])}")
        if r["draft_reply"]:
            label = "Draft reply (approve to send)" if r["outcome"] == "DRAFT_READY" else "Holding reply (optional)"
            lines.append("")
            lines.append(f"**{label}:**")
            lines.append("")
            lines.append("```text")
            lines.append(r["draft_reply"])
            lines.append("```")
        lines.append("")
    return lines


def write_review(rows, path):
    lines = ["# Support inbox review queue", "", summary(rows), "", NOTICE, "",
             "Tip: open `review.html` for the same queue with approve / edit / reject buttons.", ""]
    for title, keep in SECTIONS:
        chosen = [r for r in rows if keep(r)]
        lines.append(f"## {title} ({len(chosen)})")
        lines.append("")
        if not chosen:
            lines.append("_None._")
            lines.append("")
        for block in thread_blocks(chosen):
            lines.extend(_render_block(block))
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def write_all(rows, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    write_json(rows, os.path.join(out_dir, "triage.json"))
    write_csv(rows, os.path.join(out_dir, "triage.csv"))
    write_review(rows, os.path.join(out_dir, "review.md"))
    write_review_html(rows, os.path.join(out_dir, "review.html"))
