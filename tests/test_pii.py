"""Personal ID numbers must never reach any output file."""

import os
import unittest

from helpers import fresh_run

from triage.redact import redact

# From the sample: m08's Aadhaar and m03's phone, in the forms a leak could take.
SECRETS = ["4521 8890 1234", "452188901234", "8890 1234", "90000 11223", "9000011223", "11223"]


class Pii(unittest.TestCase):
    def test_redact_aadhaar(self):
        text, found = redact("Aadhaar no 4521 8890 1234. Ticket SR-40141.")
        self.assertEqual(text, "Aadhaar no [AADHAAR REDACTED]. Ticket SR-40141.")
        self.assertEqual(found, ["aadhaar"])

    def test_redact_phone_keeps_only_last_4_digits(self):
        text, found = redact("Call me on +91 90000 11223.")
        self.assertEqual(text, "Call me on [PHONE ••••••1223].")
        self.assertEqual(found, ["phone"])
        self.assertNotIn("11223", text)  # never more than 4 digits survive

    def test_redact_phone_without_country_code(self):
        self.assertEqual(redact("ph 9876543210")[0], "ph [PHONE ••••••3210]")

    def test_ticket_numbers_are_not_redacted(self):
        self.assertEqual(redact("SR-40112 and KH-77821")[0], "SR-40112 and KH-77821")

    def test_nothing_personal_in_a_fresh_run(self):
        rows, _, tmp = fresh_run()
        try:
            files = os.listdir(tmp.name)
            self.assertEqual(sorted(files), ["review.html", "review.md", "triage.csv", "triage.json"])
            # every output file is checked below, the HTML work screen included
            for name in files:
                with open(os.path.join(tmp.name, name), encoding="utf-8") as f:
                    content = f.read()
                for secret in SECRETS:
                    self.assertNotIn(secret, content, f"{secret!r} leaked into {name}")
            self.assertIn("aadhaar", rows["m08"]["pii_redacted"])
            self.assertIn("phone", rows["m03"]["pii_redacted"])
        finally:
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
