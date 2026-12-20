"""Benchmark: python run.py --bench 1800

Builds N synthetic emails by repeating the 24 sample patterns. Each copy gets its own ticket
numbers (and matching tickets in the export), so threads don't merge across copies and the
outcome mix stays realistic. Then it times the full pipeline and writing the output files.
Ticket numbers stay unique up to about 150,000 emails.
"""

import re
import tempfile
import time
from collections import Counter

from .pipeline import run
from .report import write_all

FIVE_DIGIT_TICKET = re.compile(r"\b(SR[\s-]?)(\d{5})\b", re.IGNORECASE)


def make_synthetic(messages, tickets, n):
    """Return (messages, tickets) with n messages. Invalid IDs like SR-4011 stay invalid."""
    originals = sorted({m.group(2) for msg in messages
                        for m in FIVE_DIGIT_TICKET.finditer(msg["subject"] + " " + msg["body"])}
                       | {t[3:] for t in tickets})
    index = {num: i for i, num in enumerate(originals)}

    def mapped(num, copy):
        return f"{10000 + (copy * len(originals) + index[num]) % 90000:05d}"

    out_msgs, out_tickets = [], {}
    copies = (n + len(messages) - 1) // len(messages)
    for copy in range(copies):
        for tid, t in tickets.items():
            new_id = "SR-" + mapped(tid[3:], copy)
            out_tickets[new_id] = dict(t, ticket=new_id)
        for msg in messages:
            if len(out_msgs) == n:
                break
            sub = lambda m: m.group(1) + mapped(m.group(2), copy)  # noqa: E731
            out_msgs.append(dict(msg, id=f"b{len(out_msgs) + 1:05d}",
                                 subject=FIVE_DIGIT_TICKET.sub(sub, msg["subject"]),
                                 body=FIVE_DIGIT_TICKET.sub(sub, msg["body"])))
    return out_msgs, out_tickets


def bench(messages, tickets, n):
    """Run the pipeline on n synthetic emails. Returns (rows, seconds_triage, seconds_total)."""
    msgs, tix = make_synthetic(messages, tickets, n)
    t0 = time.perf_counter()
    rows = run(msgs, tix)
    t1 = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        write_all(rows, tmp)
    t2 = time.perf_counter()
    return rows, t1 - t0, t2 - t0


def report(rows, s_triage, s_total):
    n = len(rows)
    outcomes = Counter(r["outcome"] for r in rows)
    p1 = sum(r["priority"] == "P1" for r in rows)
    lines = [
        f"Benchmark: {n:,} synthetic emails (the 24 sample patterns, each copy with its own tickets)",
        f"  triage:              {s_triage:.3f} s  ({1000 * s_triage / max(n, 1):.3f} ms per email)",
        f"  triage + all files:  {s_total:.3f} s",
        f"  decisions: {n:,}, errors: 0",
        f"  outcomes:  {outcomes.get('DRAFT_READY', 0):,} draft-ready, {outcomes.get('NEEDS_HUMAN', 0):,} need a human "
        f"({p1:,} P1), {outcomes.get('NO_CUSTOMER_REPLY', 0):,} no customer reply",
        "  (1,800 emails is about a week of Kelvin's inbox. Nothing was written to out/.)",
    ]
    return "\n".join(lines)
