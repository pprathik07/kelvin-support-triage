"""Every date and time in a reply must come from the ticket record, and nowhere else."""

import re
import unittest
from datetime import datetime, timedelta, timezone

from helpers import fresh_run

from triage import templates
from triage.pipeline import triage_message
from triage.templates import format_date, format_slot

IST = timezone(timedelta(hours=5, minutes=30))

MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
DATE_RE = re.compile(r"\b(\d{1,2}) (" + MONTHS + r")\b")
TIME_RE = re.compile(r"\b\d{1,2}(?::\d{2})?(?:\s?(?:AM|PM))?\s?[–-]\s?\d{1,2}(?::\d{2})?\s?(?:AM|PM)\b")
DAY_RE = re.compile(r"\b(today|tomorrow|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b", re.I)


class NoInventedFacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.tickets, cls.tmp = fresh_run()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_dates_and_slots_match_the_ticket(self):
        checked = 0
        for mid, r in self.rows.items():
            draft = r["draft_reply"]
            if not draft:
                continue
            dates, times = DATE_RE.findall(draft), TIME_RE.findall(draft)
            if not dates and not times:
                continue
            ticket = self.tickets.get(r["ticket_id"])
            self.assertIsNotNone(ticket, f"{mid}: draft has a date but no ticket")
            expected = format_date(ticket["visit_date"])
            for day, month in dates:
                self.assertIn(f"{day} {month}", expected, f"{mid}: date not from ticket")
                self.assertIn(expected, draft, f"{mid}: weekday/date mismatch")
            for t in times:
                self.assertEqual(t, format_slot(ticket["slot"]), f"{mid}: slot not from ticket")
            checked += 1
        self.assertGreaterEqual(checked, 7)  # scheduled tickets with drafts

    def test_tomorrow_is_relative_to_the_email_not_today(self):
        # Emails are from Fri 11 Dec; SR-40099 and SR-40144 are due Sat 12 Dec.
        for mid in ("m12", "m17", "m22"):
            self.assertIn("tomorrow, Saturday 12 December", self.rows[mid]["draft_reply"], mid)
        # SR-40155 is Tue 15 Dec: not "tomorrow".
        self.assertNotIn("tomorrow", self.rows["m09"]["draft_reply"])
        self.assertIn("Tuesday 15 December, 10 AM–1 PM", self.rows["m09"]["draft_reply"])

    def test_unknown_or_invalid_ticket_gets_no_date(self):
        for mid in ("m14", "m21"):
            draft = self.rows[mid]["draft_reply"]
            self.assertFalse(DATE_RE.search(draft), mid)
            self.assertFalse(TIME_RE.search(draft), mid)
            self.assertFalse(DAY_RE.search(draft), mid)

    def test_not_in_export_is_never_called_nonexistent(self):
        r = self.rows["m21"]
        text = (r["draft_reply"] + " " + r["reason"]).lower()
        self.assertIn("not in the 07:00 export", text)
        self.assertNotIn("does not exist", text)
        self.assertNotIn("invalid", r["draft_reply"].lower())

    def test_part_wait_gives_no_date(self):
        self.assertFalse(DATE_RE.search(self.rows["m10"]["draft_reply"]))
        self.assertIn("spare part", self.rows["m10"]["draft_reply"])


def opening(draft):
    """The reply's first line after 'Hello,'."""
    return draft.split("\n\n")[1]


class RepliesOpenRight(unittest.TestCase):
    """'Yes,' is itself a claim, so it must come from the ticket, like any date.
    The apology belongs only to customers who had to write more than once."""

    @classmethod
    def setUpClass(cls):
        cls.rows, cls.tickets, cls.tmp = fresh_run()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_repeat_thread_opens_with_apology_then_yes(self):
        # m12 "Can you tell me when...?" + m22 "Is it tomorrow or not?"; SR-40099 is tomorrow.
        for mid in ("m12", "m22"):
            self.assertTrue(opening(self.rows[mid]["draft_reply"]).startswith(
                "Sorry we didn't reply sooner. Yes, as of this morning's update"), mid)
        self.assertEqual(self.rows["m12"]["draft_reply"], self.rows["m22"]["draft_reply"])  # one reply
        self.assertIn("\u201cIs it tomorrow or not?\u201d", self.rows["m12"]["reason"])

    def test_confirmed_yes_no_question_opens_with_yes(self):
        self.assertTrue(opening(self.rows["m17"]["draft_reply"]).startswith("Yes, as of this morning's update"))

    def test_other_replies_open_as_before(self):
        for mid in ("m05", "m09", "m19"):  # status requests, not yes/no questions
            self.assertTrue(opening(self.rows[mid]["draft_reply"]).startswith("Thank you for writing to us."), mid)
        for mid, r in self.rows.items():
            if mid not in ("m12", "m22"):
                self.assertNotIn("Sorry we didn't reply sooner", r["draft_reply"], mid)
            if mid not in ("m12", "m17", "m22"):
                self.assertNotIn("Yes,", r["draft_reply"], mid)

    def test_yes_only_when_the_ticket_confirms_the_day(self):
        sat = self.tickets["SR-40099"]                    # scheduled Saturday 12 December
        fri = sat["visit_date"] - timedelta(days=1)       # email on Friday 11 December
        cases = [
            (["Is it tomorrow or not?"], True),
            (["Will the technician come on Saturday?"], True),
            (["Is it today?"], False),                    # wrong day: just state the date
            (["Is it Monday?"], False),
            (["Is it tomorrow?", "Is it today?"], False), # mixed: no blanket "Yes"
            (["Can you tell me when it is tomorrow?"], False),  # wh-question, not yes/no
            (["When is the visit?"], False),
            (["Please confirm the date."], False),
        ]
        for bodies, expected in cases:
            self.assertEqual(templates.ticket_confirms(bodies, sat, fri), expected, bodies)
        not_scheduled = dict(sat, status="awaiting_part")
        self.assertFalse(templates.ticket_confirms(["Is it tomorrow?"], not_scheduled, fri))

    def test_a_single_email_gets_no_apology(self):
        msg = {"id": "x1", "received": datetime(2026, 12, 11, 15, 30, tzinfo=IST),
               "subject": "", "body": "SR-40099 again. Is it tomorrow or not?"}
        alone = triage_message(msg, self.tickets)["draft_reply"]
        self.assertTrue(opening(alone).startswith("Yes, as of"))
        in_thread = triage_message(msg, self.tickets, thread=["m12", "x1"])["draft_reply"]
        self.assertTrue(opening(in_thread).startswith("Sorry we didn't reply sooner. Yes, as of"))


if __name__ == "__main__":
    unittest.main()
