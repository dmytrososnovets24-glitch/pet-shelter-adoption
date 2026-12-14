"""The API container of ShelterAdopt. It turns a request into a call, and a result into an answer.

Run:   python src/api.py
POST /adoption-requests is the message of the sequence diagram in docs/3-behavior.
"""
import json
import re
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit

import adoption_requests
import db as database

EVENTS = ("approve", "reject", "withdraw", "handOver")      # the events a person can send; "expire" is a time event


class Api(BaseHTTPRequestHandler):
    db = None  # set by serve()

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/pets":                                                    # UC1 Browse Pets
            return self.run(200, adoption_requests.pets)
        match = re.fullmatch(r"/adoption-requests/(\d+)", path)
        if match:
            return self.run(200, adoption_requests.get, int(match[1]))
        self.answer(404, {"error": "no such address"})

    def do_POST(self):
        body = self.read_json()
        if self.path == "/adoption-requests":                                  # UC2 Apply for Adoption
            fields = ("adopterId", "petId", "homeType", "motivation")
            if not all(field in body for field in fields):
                return self.answer(400, {"error": "adopterId, petId, homeType and motivation are required"})
            return self.run(201, adoption_requests.apply, *(body[field] for field in fields))
        match = re.fullmatch(r"/adoption-requests/(\d+)/(\w+)", self.path)
        if match and match[2] in EVENTS:                                       # UC3, UC5 and UC6
            return self.run(200, adoption_requests.change, int(match[1]), match[2], body.get("note"))
        self.answer(404, {"error": "no such address"})

    def run(self, success_status, operation, *arguments):
        try:
            adoption_requests.run_time_events(self.db)              # overdue requests first, then the request
            adoption_requests.send_pending_notifications(self.db)   # e-mails that could not be sent before (6a)
            self.answer(success_status, operation(self.db, *arguments))
        except adoption_requests.InvalidRequest as problem:
            self.answer(400, {"error": str(problem)})
        except adoption_requests.NotAllowed as rule:
            answer = {"error": str(rule)}
            if rule.existing_request:
                answer["existingRequest"] = rule.existing_request
            self.answer(409, answer)
        except adoption_requests.NotFound as missing:
            self.answer(404, {"error": str(missing)})

    def read_json(self):
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except ValueError:
            return {}
        return body if isinstance(body, dict) else {}

    def answer(self, status, body):
        data = json.dumps(body, ensure_ascii=False, indent=2).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):  # keep the console quiet
        pass


def serve(db, port=8000):
    Api.db = db
    return HTTPServer(("127.0.0.1", port), Api)


if __name__ == "__main__":
    server = serve(database.connect("shelter.db", demo_data=True))
    print("ShelterAdopt API: http://localhost:8000   (stop with Ctrl+C)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("stopped")
