"""Scale (--bench), the stateless core, and client-editable rules."""

import json
import os
import tempfile
import unittest
from collections import Counter
from datetime import datetime, timedelta, timezone

from helpers import DATA

from triage.bench import bench, make_synthetic
from triage.classify import RULES_PATH, load_rules
from triage.load import load
from triage.pipeline import run, triage_message

IST = timezone(timedelta(hours=5, minutes=30))


class Bench(unittest.TestCase):
    def test_1800_emails_no_crashes_same_mix_as_sample(self):
        messages, tickets, _ = load(DATA)
        rows, s_triage, _ = bench(messages, tickets, 1800)
        self.assertEqual(len(rows), 1800)
        self.assertTrue(all(r["outcome"] for r in rows))
        # 75 copies of the sample, each with its own tickets: exactly 75x the sample's mix.
        mix = Counter(r["outcome"] for r in rows)
        self.assertEqual(mix, Counter({"DRAFT_READY": 675, "NEEDS_HUMAN": 975, "NO_CUSTOMER_REPLY": 150}))
        self.assertLess(s_triage, 10)  # generous; it takes about 0.1 s

    def test_synthetic_tickets_dont_merge_threads(self):
        messages, tickets, _ = load(DATA)
        msgs, tix = make_synthetic(messages, tickets, 48)
        self.assertEqual(len(tix), 2 * len(tickets))
        rows = run(msgs, tix)
        threads = Counter(r["thread_key"] for r in rows if r["thread_key"].startswith("SR-"))
        self.assertEqual(max(threads.values()), 3)  # the SR-40112 pattern, once per copy
        self.assertIn("SR-4011", " ".join(m["body"] for m in msgs))  # invalid IDs stay invalid


class StatelessCore(unittest.TestCase):
    def test_single_email_matches_batch(self):
        messages, tickets, _ = load(DATA)
        batch = {r["id"]: r for r in run(messages, tickets)}
        for m in messages:
            if m["id"] in ("m05", "m11", "m14", "m20", "m21"):
                self.assertEqual(triage_message(m, tickets), batch[m["id"]], m["id"])


class EditableRules(unittest.TestCase):
    def test_new_safety_keyword_moves_a_message_to_p1(self):
        messages, tickets, _ = load(DATA)
        msg = {"id": "x1", "received": datetime(2026, 12, 11, 9, 0, tzinfo=IST),
               "subject": "Status", "body": "SR-40087 status please. The plug is fizzing."}
        before = run([msg], tickets)[0]
        self.assertEqual(before["outcome"], "DRAFT_READY")

        with open(RULES_PATH, encoding="utf-8") as f:
            raw = json.load(f)
        raw["safety"].append("fizzing")
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "rules.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(raw, f)
            after = run([msg], tickets, rules=load_rules(path))[0]
        self.assertEqual((after["category"], after["outcome"], after["priority"]), ("safety", "NEEDS_HUMAN", "P1"))

    def test_rules_file_has_every_category(self):
        rules = load_rules()
        for key in ("safety", "misconduct", "legal", "repeat_failure", "invoice", "invoice_context",
                    "sales", "refund", "cancel", "documents", "new_request", "status", "hinglish"):
            self.assertIn(key, rules)


if __name__ == "__main__":
    unittest.main()
