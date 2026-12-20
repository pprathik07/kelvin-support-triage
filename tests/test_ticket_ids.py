import unittest

import helpers  # noqa: F401  (puts the project on sys.path)

from triage.extract import extract_order_ids, extract_ticket_ids


class TicketIds(unittest.TestCase):
    def test_lowercase_with_space_is_normalised(self):
        self.assertEqual(extract_ticket_ids("sr 40133 kab hoga please batao"), [("SR-40133", True)])

    def test_four_digits_is_invalid_and_never_guessed(self):
        refs = extract_ticket_ids("SR-4011 status please, booked on Monday.")
        self.assertEqual(refs, [("SR-4011", False)])
        self.assertNotIn("SR-40112", [t for t, _ in refs])

    def test_six_digits_is_invalid(self):
        self.assertEqual(extract_ticket_ids("SR-401120"), [("SR-401120", False)])

    def test_standard_and_repeated(self):
        self.assertEqual(extract_ticket_ids("Ticket SR-40112. Still nobody. SR-40112."), [("SR-40112", True)])

    def test_no_ticket(self):
        self.assertEqual(extract_ticket_ids("I want to book installation for a new geyser"), [])

    def test_order_ids(self):
        self.assertEqual(extract_order_ids("Order KH-77821."), ["KH-77821"])


if __name__ == "__main__":
    unittest.main()
