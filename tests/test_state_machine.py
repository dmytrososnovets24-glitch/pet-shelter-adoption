"""Tests that come from the state machine and the state-event table of docs/3-behavior.

Run:   python -m unittest discover -s tests -v
"""
import sqlite3
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import adoption_requests  # noqa: E402
import db as database  # noqa: E402

EVENTS = ["approve", "reject", "withdraw", "handOver", "expire"]
REFUSE = None
# The state-event table of Lab 3, cell by cell, in the order of EVENTS ("n/a" is refused, too)
TABLE = {
    "Submitted": ["Approved", "Rejected", "Withdrawn", REFUSE, REFUSE],
    "Approved":  [REFUSE, "Rejected", "Withdrawn", "Completed", "Expired"],
    "Rejected":  [REFUSE, REFUSE, REFUSE, REFUSE, REFUSE],
    "Withdrawn": [REFUSE, REFUSE, "Withdrawn", REFUSE, REFUSE],
    "Completed": [REFUSE, REFUSE, REFUSE, REFUSE, REFUSE],
    "Expired":   [REFUSE, REFUSE, REFUSE, REFUSE, REFUSE],
}
MOTIVATION = "We have a quiet flat and work from home."


class StateEventTable(unittest.TestCase):
    def test_every_cell(self):
        for state, cells in TABLE.items():
            for event, expected in zip(EVENTS, cells, strict=True):
                with self.subTest(state=state, event=event):
                    if expected is REFUSE:
                        with self.assertRaises(adoption_requests.NotAllowed):
                            adoption_requests.next_state(state, event)
                    else:
                        self.assertEqual(adoption_requests.next_state(state, event), expected)


class LifeCycleInTheDatabase(unittest.TestCase):
    """The same life cycle through the real operations, with the guard and the effects. "Now" is always given."""

    def setUp(self):
        self.db = database.connect(":memory:", demo_data=True)
        self.addCleanup(self.db.close)
        self.now = datetime(2027, 3, 1, 10, 0)

    def apply(self, adopter, pet=2):
        return adoption_requests.apply(self.db, adopter, pet, "Apartment", MOTIVATION, self.now)

    def change(self, request, event, note=None, now=None):
        return adoption_requests.change(self.db, request["id"], event, note, now or self.now)

    def status(self, request):
        return adoption_requests.get(self.db, request["id"])["status"]

    def emails_to(self, request):
        return [row[0] for row in self.db.execute(
            "SELECT subject FROM notifications WHERE adoption_request_id = ? ORDER BY id", (request["id"],))]

    def test_tc1_approved_and_handed_over_rejects_the_others(self):
        first, second = self.apply(1), self.apply(2)
        self.change(first, "approve")
        self.change(first, "handOver")
        self.assertEqual((self.status(first), self.status(second)), ("Completed", "Rejected"))
        self.assertEqual(adoption_requests.get(self.db, second["id"])["decisionNote"], "the pet has been adopted")
        self.assertEqual(self.emails_to(second), ["New adoption request", "Request rejected"])
        self.assertNotIn(2, [pet["petId"] for pet in adoption_requests.pets(self.db, self.now)])

    def test_tc2_approval_expires_after_7_days(self):                   # the time event, finding F3
        request = self.apply(1)
        self.change(request, "approve")
        adoption_requests.run_time_events(self.db, self.now + timedelta(days=6, hours=23))
        self.assertEqual(self.status(request), "Approved")
        adoption_requests.run_time_events(self.db, self.now + timedelta(days=7))
        self.assertEqual(self.status(request), "Expired")
        self.assertEqual(self.emails_to(request)[-1], "Request expired")
        with self.assertRaises(adoption_requests.NotAllowed):
            self.change(request, "handOver", now=self.now + timedelta(days=8))
        self.assertEqual(self.apply(1)["status"], "Submitted")             # the adopter may apply again

    def test_tc3_second_approval_for_one_pet_is_refused(self):          # finding F2
        first, second = self.apply(1), self.apply(2)
        self.change(first, "approve")
        with self.assertRaises(adoption_requests.NotAllowed):
            self.change(second, "approve")
        self.assertEqual(self.status(second), "Submitted")

    def test_tc4_rejecting_an_approved_request_frees_the_pet(self):     # finding F1
        first, second = self.apply(1), self.apply(2)
        self.change(first, "approve")
        self.change(first, "reject", "the home visit failed: no dogs allowed in the building")
        self.change(second, "approve")
        self.assertEqual((self.status(first), self.status(second)), ("Rejected", "Approved"))

    def test_tc5_repeated_withdraw_changes_nothing(self):               # finding F4
        request = self.apply(1)
        withdrawn = self.change(request, "withdraw")
        self.assertEqual(self.change(request, "withdraw"), withdrawn)
        self.assertEqual(self.status(request), "Withdrawn")

    def test_tc6_hand_over_without_approval_is_refused(self):           # finding F3
        request = self.apply(1)
        with self.assertRaises(adoption_requests.NotAllowed):
            self.change(request, "handOver")
        self.assertEqual(self.status(request), "Submitted")


class DatabaseKeepsTheOnlyOneRules(unittest.TestCase):
    """ADR-001: even a write that skips the checks of the code is refused by the partial unique indexes."""

    def setUp(self):
        self.db = database.connect(":memory:", demo_data=True)
        self.addCleanup(self.db.close)

    def insert(self, adopter, pet, status):
        with self.db:
            self.db.execute("INSERT INTO adoption_requests (adopter_id, pet_id, created_at, home_type, motivation,"
                            " status) VALUES (?, ?, '2027-03-01', 'Apartment', ?, ?)",
                            (adopter, pet, MOTIVATION, status))

    def test_one_active_request_per_adopter(self):                       # BR-2
        self.insert(1, 1, "Submitted")
        self.insert(1, 2, "Withdrawn")                                    # not active: allowed
        with self.assertRaises(sqlite3.IntegrityError):
            self.insert(1, 3, "Approved")

    def test_one_approved_request_per_pet(self):                         # BR-1
        self.insert(1, 2, "Approved")
        self.insert(2, 2, "Submitted")                                    # waiting: allowed
        with self.assertRaises(sqlite3.IntegrityError):
            self.insert(3, 2, "Completed")


if __name__ == "__main__":
    unittest.main()
