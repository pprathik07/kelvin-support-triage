"""The decision we'd least want to get wrong: a dangerous email getting a template reply."""

import unittest
from datetime import datetime, timedelta, timezone

from helpers import fresh_run

from triage.pipeline import run

IST = timezone(timedelta(hours=5, minutes=30))


class SafetyRouting(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.tickets, cls.tmp = fresh_run()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def assert_p1_human(self, mid):
        r = self.rows[mid]
        self.assertEqual(r["outcome"], "NEEDS_HUMAN", mid)
        self.assertEqual(r["priority"], "P1", mid)
        self.assertEqual(r["route"] in ("Service manager", "Dispatch"), True, mid)

    def test_burning_smell_goes_to_a_person(self):
        self.assert_p1_human("m11")
        self.assertEqual(self.rows["m11"]["category"], "safety")
        self.assertIn("unplugged", self.rows["m11"]["draft_reply"])  # holding reply only

    def test_cash_demand_goes_to_a_person_with_no_draft(self):
        self.assert_p1_human("m20")
        self.assertEqual(self.rows["m20"]["category"], "misconduct")
        self.assertEqual(self.rows["m20"]["draft_reply"], "")

    def test_forum_threat_goes_to_a_person_with_no_draft(self):
        self.assert_p1_human("m03")
        self.assertEqual(self.rows["m03"]["draft_reply"], "")

    def test_three_emails_on_one_ticket_go_to_a_person(self):
        for mid in ("m01", "m07", "m15"):
            self.assert_p1_human(mid)
            self.assertEqual(self.rows[mid]["thread_key"], "SR-40112")
            self.assertEqual(self.rows[mid]["draft_reply"], "")

    def test_no_dangerous_email_is_draft_ready(self):
        for mid in ("m03", "m11", "m20", "m01", "m07", "m15"):
            self.assertNotEqual(self.rows[mid]["outcome"], "DRAFT_READY", mid)

    def test_safety_beats_a_ticket_number(self):
        """A status question that also mentions sparks must not get a status template."""
        msg = {"id": "x1", "received": datetime(2026, 12, 11, 9, 0, tzinfo=IST),
               "subject": "Status", "body": "SR-40087 status? Also the AC is sparking."}
        row = run([msg], self.tickets)[0]
        self.assertEqual((row["category"], row["outcome"], row["priority"]), ("safety", "NEEDS_HUMAN", "P1"))

    def test_missed_slot_goes_to_a_person(self):
        """SR-40112 was due today 10:00-13:00. An email at 14:00 means the visit was missed."""
        msg = {"id": "x2", "received": datetime(2026, 12, 11, 14, 0, tzinfo=IST),
               "subject": "technician", "body": "Any update on SR-40112?"}
        row = run([msg], self.tickets)[0]
        self.assertEqual((row["outcome"], row["priority"]), ("NEEDS_HUMAN", "P1"))
        self.assertIn("missed_slot", row["flags"])

    def test_no_show_while_the_window_is_open_is_visit_at_risk(self):
        """Export says today 10:00-13:00; at 11:00 the customer says nobody came. Not a conflict yet, but
        still no 'scheduled' template: Dispatch checks with the technician."""
        msg = {"id": "x3", "received": datetime(2026, 12, 11, 11, 0, tzinfo=IST),
               "subject": "SR-40112", "body": "SR-40112. No one came. Please check."}
        row = run([msg], self.tickets)[0]
        self.assertEqual((row["outcome"], row["priority"], row["route"]), ("NEEDS_HUMAN", "P2", "Dispatch"))
        self.assertIn("visit_at_risk", row["flags"])
        self.assertNotIn("data_conflict", row["flags"])
        self.assertIn("window still open", row["conflict"])
        self.assertIn("Customer: \u201cNo one came.\u201d", row["conflict"])

    def test_no_show_after_the_window_ended_is_a_data_conflict(self):
        msg = {"id": "x5", "received": datetime(2026, 12, 11, 13, 30, tzinfo=IST),
               "subject": "SR-40112", "body": "SR-40112. No one came. Please check."}
        row = run([msg], self.tickets)[0]
        self.assertEqual(row["outcome"], "NEEDS_HUMAN")
        self.assertIn("data_conflict", row["flags"])
        self.assertNotIn("visit_at_risk", row["flags"])
        self.assertEqual(row["draft_reply"], "")

    def test_sample_thread_is_visit_at_risk_not_a_conflict(self):
        """SR-40112's emails came at 08:02, 09:41 and 12:22, before the 13:00 window end."""
        for mid in ("m01", "m07", "m15"):
            self.assertIn("visit_at_risk", self.rows[mid]["flags"], mid)
            self.assertNotIn("data_conflict", self.rows[mid]["flags"], mid)

    def test_no_conflict_when_the_visit_is_still_ahead(self):
        msg = {"id": "x4", "received": datetime(2026, 12, 11, 11, 0, tzinfo=IST),
               "subject": "SR-40087", "body": "SR-40087 status? Nobody has called me yet."}
        row = run([msg], self.tickets)[0]   # SR-40087 is due tomorrow
        self.assertEqual(row["conflict"], "")
        self.assertEqual(row["outcome"], "DRAFT_READY")

    def test_cancel_for_tomorrow_is_p2(self):
        r = self.rows["m13"]
        self.assertEqual((r["outcome"], r["priority"], r["route"]), ("NEEDS_HUMAN", "P2", "Dispatch"))


def one(tickets, body, subject="SR-40087", hour=9):
    msg = {"id": "x", "received": datetime(2026, 12, 11, hour, 0, tzinfo=IST), "subject": subject, "body": body}
    return run([msg], tickets)[0]


class TicketNumberAloneIsNotAStatusQuestion(unittest.TestCase):
    """Before the fix, any email with a ticket number got the status template."""

    @classmethod
    def setUpClass(cls):
        cls.rows, cls.tickets, cls.tmp = fresh_run()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_ticket_number_without_a_status_question_goes_to_a_person(self):
        row = one(self.tickets, "Regarding SR-40087, my neighbour said the compressor is the problem.",
                  subject="AC")
        self.assertEqual((row["category"], row["outcome"]), ("other", "NEEDS_HUMAN"))
        self.assertEqual(row["draft_reply"], "")
        self.assertIn("SR-40087", row["reason"])

    def test_ticket_number_with_a_status_word_still_gets_a_draft(self):
        row = one(self.tickets, "When is SR-40087 coming?", subject="Visit")
        self.assertEqual((row["category"], row["outcome"]), ("status", "DRAFT_READY"))

    def test_two_tickets_in_one_email_go_to_a_person(self):
        row = one(self.tickets, "SR-40087 and SR-40099, when are they coming?", subject="Two visits")
        self.assertEqual((row["outcome"], row["route"]), ("NEEDS_HUMAN", "Support"))
        self.assertIn("multiple_tickets", row["flags"])
        self.assertIn("SR-40087, SR-40099", row["reason"])
        self.assertEqual(row["draft_reply"], "")

    def test_same_ticket_twice_is_still_one_ticket(self):
        row = one(self.tickets, "SR-40087 status? Again, SR-40087.", subject="Status")
        self.assertEqual(row["outcome"], "DRAFT_READY")


class NewKeywords(unittest.TestCase):
    """Common phrasings the first keyword lists missed (rules.json)."""

    @classmethod
    def setUpClass(cls):
        cls.rows, cls.tickets, cls.tmp = fresh_run()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_safety_phrasings_go_to_a_person_p1(self):
        for body in ("AC caught flames, SR-40087", "Fridge se dhuan aa raha hai, SR-40087 kab aayega",
                     "Geyser mein aag lagi, SR-40087", "Wire jal gaya, SR-40087 status?",
                     "Washing machine se current lag raha hai, SR-40087", "There's a gas leak near the stove, SR-40087",
                     "Gas smell from the fridge, when is SR-40087?"):
            row = one(self.tickets, body, subject="Help")
            self.assertEqual((row["category"], row["outcome"], row["priority"]), ("safety", "NEEDS_HUMAN", "P1"), body)
            self.assertNotIn("tomorrow", row["draft_reply"], body)   # holding reply only, never the visit date

    def test_everyday_uses_of_those_words_are_not_safety(self):
        for body in ("What is the current status of SR-40087?", "SR-40087 is for an AC gas refill, when?",
                     "Jal board water purifier, SR-40087 status"):
            self.assertNotEqual(one(self.tickets, body)["category"], "safety", body)

    def test_misconduct_phrasings_go_to_a_person_p1(self):
        for body in ("The technician demanded ₹300 for SR-40087.", "He asked for an extra charge, SR-40087",
                     "Technician ne extra paise maange, SR-40087", "Usne paise maange bina bill ke, SR-40087"):
            row = one(self.tickets, body, subject="Technician")
            self.assertEqual((row["category"], row["outcome"], row["priority"]),
                             ("misconduct", "NEEDS_HUMAN", "P1"), body)
            self.assertEqual(row["draft_reply"], "", body)

    def test_reschedule_goes_to_dispatch(self):
        row = one(self.tickets, "Can you reschedule SR-40087 to another day? I'm travelling.", subject="Visit")
        self.assertEqual((row["category"], row["outcome"], row["route"]), ("reschedule", "NEEDS_HUMAN", "Dispatch"))
        self.assertEqual(row["priority"], "P2")              # SR-40087's visit is tomorrow
        self.assertEqual(row["draft_reply"], "")
        self.assertIn("tomorrow", row["reason"])

    def test_hinglish_reschedule(self):
        row = one(self.tickets, "SR-40087 kal nahi ho payega, date change kar do", subject="Visit")
        self.assertEqual((row["category"], row["route"]), ("reschedule", "Dispatch"))


if __name__ == "__main__":
    unittest.main()
