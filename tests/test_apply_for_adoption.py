"""UC2 Apply for Adoption, the vertical slice: HTTP request -> API -> business rules -> database.

Run:   python -m unittest discover -s tests -v
"""
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import api  # noqa: E402
import db as database  # noqa: E402
import email_service  # noqa: E402

MOTIVATION = "We have a big yard and two children who love dogs."


class ApplyForAdoption(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.database_file = str(Path(folder.name) / "test.db")
        database.connect(self.database_file, demo_data=True).close()
        self.start_api()
        self.addCleanup(self.stop_api)

    def start_api(self):
        self.server = api.serve(None, port=0)                       # port 0: any free port
        ready = threading.Event()

        def run():  # the API runs in its own thread, with its own database connection
            api.Api.db = database.connect(self.database_file)
            ready.set()
            self.server.serve_forever(poll_interval=0.05)
            api.Api.db.close()

        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()
        ready.wait()

    def stop_api(self):
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()

    def call(self, method, path, body=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.server.server_port}{path}", method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.loads(error.read())

    def apply(self, adopter=1, pet=2, home_type="HouseWithYard", motivation=MOTIVATION):
        return self.call("POST", "/adoption-requests", {"adopterId": adopter, "petId": pet,
                                                        "homeType": home_type, "motivation": motivation})

    def stored(self, sql):
        """Looks into the database behind the API."""
        db = database.connect(self.database_file)
        try:
            return [tuple(row) for row in db.execute(sql)]
        finally:
            db.close()

    def test_main_success_scenario_survives_a_restart(self):
        status, pets = self.call("GET", "/pets")
        self.assertEqual((status, [pet["name"] for pet in pets]), (200, ["Barsik", "Rex", "Luna"]))
        status, request = self.apply()
        self.assertEqual((status, request["status"], request["unsentNotifications"]), (201, "Submitted", 0))
        self.assertEqual(self.stored("SELECT recipient, sent_at IS NOT NULL FROM notifications"),
                         [("manager@shelter.example", 1)])
        self.stop_api()
        self.start_api()
        status, again = self.call("GET", f"/adoption-requests/{request['id']}")
        self.assertEqual((status, again["status"], again["petId"]), (200, "Submitted", 2))

    def test_extension_4a_data_is_missing(self):
        status, answer = self.apply(motivation="I want a dog")
        self.assertEqual((status, answer["error"]), (400, "the motivation must be at least 20 characters long"))
        self.assertEqual(self.apply(home_type="Castle")[0], 400)
        self.assertEqual(self.stored("SELECT * FROM adoption_requests"), [])

    def test_extension_4b_the_adopter_has_an_active_request(self):
        _, first = self.apply(pet=2)
        status, answer = self.apply(pet=3)
        self.assertEqual((status, answer["error"]), (409, "you already have an active adoption request"))
        self.assertEqual(answer["existingRequest"]["id"], first["id"])
        self.assertEqual(self.stored("SELECT pet_id FROM adoption_requests"), [(2,)])

    def test_extension_4c_the_pet_has_been_adopted(self):
        _, request = self.apply(adopter=1, pet=2)
        self.call("POST", f"/adoption-requests/{request['id']}/approve")
        self.call("POST", f"/adoption-requests/{request['id']}/handOver")
        status, answer = self.apply(adopter=2, pet=2)
        self.assertEqual((status, answer["error"]), (409, "the pet has already been adopted"))
        self.assertNotIn("Rex", [pet["name"] for pet in self.call("GET", "/pets")[1]])

    def test_extension_6a_the_email_service_does_not_answer(self):
        with patch("email_service.send", side_effect=email_service.ServiceUnavailable):
            status, request = self.apply()
        self.assertEqual((status, request["status"], request["unsentNotifications"]), (201, "Submitted", 1))
        self.assertEqual(self.stored("SELECT attempts, sent_at FROM notifications"), [(1, None)])
        # the service is back: the next request to the API sends the stored e-mail first
        status, again = self.call("GET", f"/adoption-requests/{request['id']}")
        self.assertEqual((status, again["unsentNotifications"]), (200, 0))

    def test_decisions_through_the_api(self):
        _, request = self.apply()
        status, answer = self.call("POST", f"/adoption-requests/{request['id']}/reject", {})
        self.assertEqual((status, answer["error"]), (400, "a rejection needs a reason in 'note'"))
        status, rejected = self.call("POST", f"/adoption-requests/{request['id']}/reject",
                                     {"note": "dogs are not allowed in the building"})
        self.assertEqual((status, rejected["status"]), (200, "Rejected"))
        self.assertEqual(self.call("POST", f"/adoption-requests/{request['id']}/approve")[0], 409)

    def test_broken_requests(self):
        self.assertEqual(self.apply(adopter=99)[0], 404)
        self.assertEqual(self.call("GET", "/adoption-requests/99")[0], 404)
        self.assertEqual(self.call("POST", "/adoption-requests", {"adopterId": 1})[0], 400)
        self.assertEqual(self.call("POST", "/adoption-requests/1/expire")[0], 404)   # a time event, not a request


if __name__ == "__main__":
    unittest.main()
