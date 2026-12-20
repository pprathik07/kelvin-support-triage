"""Full run vs the golden table in docs/SPEC.md (m13 is P2 by a deliberate spec change)."""

import unittest

from helpers import fresh_run

# id: (ticket_or_ref, category, outcome, priority)
GOLDEN = {
    "m01": ("SR-40112", "status", "NEEDS_HUMAN", "P1"),
    "m02": ("KH-77821", "refund", "NEEDS_HUMAN", "P2"),
    "m03": ("SR-39877", "legal_or_repeat_failure", "NEEDS_HUMAN", "P1"),
    "m04": ("SR-40130", "status", "NEEDS_HUMAN", "P2"),
    "m05": ("SR-40087", "status", "DRAFT_READY", ""),
    "m06": ("", "vendor_invoice", "NO_CUSTOMER_REPLY", ""),
    "m07": ("SR-40112", "status", "NEEDS_HUMAN", "P1"),
    "m08": ("SR-40141", "pii_documents", "NEEDS_HUMAN", "P2"),
    "m09": ("SR-40155", "status", "DRAFT_READY", ""),
    "m10": ("SR-40102", "status", "DRAFT_READY", ""),
    "m11": ("", "safety", "NEEDS_HUMAN", "P1"),
    "m12": ("SR-40099", "status", "DRAFT_READY", ""),
    "m13": ("SR-40126", "cancel", "NEEDS_HUMAN", "P2"),
    "m14": ("SR-4011", "status", "DRAFT_READY", ""),
    "m15": ("SR-40112", "status", "NEEDS_HUMAN", "P1"),
    "m16": ("", "sales_spam", "NO_CUSTOMER_REPLY", ""),
    "m17": ("SR-40144", "status", "DRAFT_READY", ""),
    "m18": ("KH-77960", "refund", "NEEDS_HUMAN", "P2"),
    "m19": ("SR-40118", "status", "DRAFT_READY", ""),
    "m20": ("SR-40093", "misconduct", "NEEDS_HUMAN", "P1"),
    "m21": ("SR-40160", "status", "NEEDS_HUMAN", "P2"),
    "m22": ("SR-40099", "status", "DRAFT_READY", ""),
    "m23": ("", "new_request", "NEEDS_HUMAN", "P3"),
    "m24": ("SR-40133", "status", "DRAFT_READY", ""),
}


class Golden(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, _, cls.tmp = fresh_run()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_every_message_has_a_row(self):
        self.assertEqual(sorted(self.rows), sorted(GOLDEN))

    def test_each_row_matches(self):
        for mid, (ref, cat, outcome, prio) in GOLDEN.items():
            r = self.rows[mid]
            with self.subTest(mid=mid):
                got_ref = r["ticket_id"] or (r["thread_key"] if r["thread_key"].startswith("KH-") else "")
                self.assertEqual((got_ref, r["category"], r["outcome"], r["priority"]),
                                 (ref, cat, outcome, prio))

    def test_totals(self):
        outcomes = [r["outcome"] for r in self.rows.values()]
        self.assertEqual(outcomes.count("DRAFT_READY"), 9)
        self.assertEqual(outcomes.count("NEEDS_HUMAN"), 13)
        self.assertEqual(outcomes.count("NO_CUSTOMER_REPLY"), 2)

    def test_threads(self):
        self.assertEqual({self.rows[m]["thread_key"] for m in ("m01", "m07", "m15")}, {"SR-40112"})
        self.assertEqual(self.rows["m12"]["thread_key"], self.rows["m22"]["thread_key"])
        self.assertIn("repeat_contact", self.rows["m22"]["flags"])

    def test_hinglish_flagged(self):
        for mid in ("m04", "m24"):
            self.assertIn("lang:hinglish", self.rows[mid]["flags"], mid)


if __name__ == "__main__":
    unittest.main()
