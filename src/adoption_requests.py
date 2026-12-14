"""Adoption requests: the business rules, UC2 Apply for Adoption and the life cycle of a request.

The state machine of docs/3-behavior lives in ONE place: the TRANSITIONS table below.
This file knows nothing about HTTP.
"""
import sqlite3
from datetime import date, datetime, timedelta

import email_service


class InvalidRequest(Exception):
    """The data of the request is incomplete (extension 4a). The API answers 400 Bad Request."""


class NotAllowed(Exception):
    """A business rule says no. The API answers 409 Conflict."""

    def __init__(self, message, existing_request=None):
        super().__init__(message)
        self.existing_request = existing_request


class NotFound(Exception):
    """No such adopter, pet or request. The API answers 404 Not Found."""


# ---------------------------------------------------------------------------------------------------
# The AdoptionRequest state machine: (state, event) -> next state. Every pair that is not listed is refused.
TRANSITIONS = {
    ("Submitted", "approve"):  "Approved",     # guard: [the pet has no Approved or Completed request] (F2)
    ("Submitted", "reject"):   "Rejected",
    ("Submitted", "withdraw"): "Withdrawn",
    ("Approved", "reject"):    "Rejected",     # finding F1: the home visit failed
    ("Approved", "withdraw"):  "Withdrawn",
    ("Approved", "handOver"):  "Completed",    # effect: reject the other Submitted requests for the pet
    ("Approved", "expire"):    "Expired",      # after(7 days)
    ("Withdrawn", "withdraw"): "Withdrawn",    # finding F4: ignore a repeated withdraw
}


def next_state(state, event):
    """The only place that decides whether an event is allowed in a state."""
    if (state, event) not in TRANSITIONS:
        raise NotAllowed(f"'{event}' is not allowed when the request is {state}")
    return TRANSITIONS[(state, event)]
# ---------------------------------------------------------------------------------------------------


HOME_TYPES = ("HouseWithYard", "HouseWithoutYard", "Apartment")
MIN_MOTIVATION = 20                       # characters
APPROVAL_PERIOD = timedelta(days=7)       # BR-3
MAX_ATTEMPTS = 5                          # an e-mail that failed five times is left for a person to look at
MANAGER_EMAIL = "manager@shelter.example"
ACTIVE = ("Submitted", "Approved")        # BR-2


def age_in_years(birth_date, today):
    """/age of the class diagram: derived, never stored."""
    born = date.fromisoformat(birth_date)
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def pets(db, now=None):
    """UC1 Browse Pets; also steps 1 and 2 of UC2. Adopted pets are not shown."""
    today = (now or datetime.now()).date()
    rows = db.execute(
        "SELECT p.id AS petId, p.name, s.name AS species, p.breed, p.birth_date, p.description,"
        " p.adoption_fee AS adoptionFee,"
        " (SELECT group_concat(v.name, ', ') FROM pet_vaccines pv JOIN vaccines v ON v.id = pv.vaccine_id"
        "  WHERE pv.pet_id = p.id) AS vaccines,"
        " EXISTS (SELECT 1 FROM adoption_requests r WHERE r.pet_id = p.id AND r.status = 'Approved') AS reserved"
        " FROM pets p JOIN species s ON s.id = p.species_id"
        " WHERE NOT EXISTS (SELECT 1 FROM adoption_requests r WHERE r.pet_id = p.id AND r.status = 'Completed')"
        " ORDER BY p.id").fetchall()
    result = []
    for row in rows:
        pet = dict(row)
        pet["age"] = age_in_years(pet.pop("birth_date"), today)
        pet["reserved"] = bool(pet["reserved"])
        result.append(pet)
    return result


def get(db, request_id):
    row = db.execute(
        "SELECT r.id, r.adopter_id AS adopterId, r.pet_id AS petId, r.created_at AS createdAt,"
        " r.home_type AS homeType, r.motivation, r.decided_at AS decidedAt, r.decision_note AS decisionNote,"
        " r.status,"
        " (SELECT COUNT(*) FROM notifications n WHERE n.adoption_request_id = r.id AND n.sent_at IS NULL)"
        "   AS unsentNotifications"
        " FROM adoption_requests r WHERE r.id = ?", (request_id,)).fetchone()
    if row is None:
        raise NotFound(f"no adoption request {request_id}")
    return dict(row)


def check_data(home_type, motivation):
    """Step 4 of UC2, the part that needs no database (extension 4a)."""
    if home_type not in HOME_TYPES:
        raise InvalidRequest(f"homeType must be one of: {', '.join(HOME_TYPES)}")
    if not isinstance(motivation, str) or len(motivation.strip()) < MIN_MOTIVATION:
        raise InvalidRequest(f"the motivation must be at least {MIN_MOTIVATION} characters long")


def apply(db, adopter_id, pet_id, home_type, motivation, now=None):
    """UC2 Apply for Adoption, steps 4 to 6 of the main success scenario."""
    now = now or datetime.now()
    check_data(home_type, motivation)                                           # extension 4a
    motivation = motivation.strip()
    try:
        with db:
            adopter = db.execute("SELECT id, name FROM adopters WHERE id = ?", (adopter_id,)).fetchone()
            pet = db.execute("SELECT id, name FROM pets WHERE id = ?", (pet_id,)).fetchone()
            if adopter is None or pet is None:
                raise NotFound("no such adopter or pet")
            active = db.execute("SELECT id FROM adoption_requests WHERE adopter_id = ? AND status IN (?, ?)",
                                (adopter_id, *ACTIVE)).fetchone()
            if active:                                                          # extension 4b
                raise NotAllowed("you already have an active adoption request", get(db, active["id"]))
            if db.execute("SELECT 1 FROM adoption_requests WHERE pet_id = ? AND status = 'Completed'",
                          (pet_id,)).fetchone():                                # extension 4c
                raise NotAllowed("the pet has already been adopted")
            request_id = db.execute(
                "INSERT INTO adoption_requests (adopter_id, pet_id, created_at, home_type, motivation, status)"
                " VALUES (?, ?, ?, ?, ?, 'Submitted')",
                (adopter_id, pet_id, now.isoformat(), home_type, motivation)).lastrowid
            # step 5 and the notification of step 6 in ONE transaction: a request never exists without it (1..*)
            notify(db, request_id, MANAGER_EMAIL, "New adoption request",
                   f"{adopter['name']} wants to adopt {pet['name']}. Home: {home_type}. Motivation: {motivation}",
                   now)
    except sqlite3.IntegrityError:
        # ADR-001: two requests passed the check at the same moment; the index refused the second one
        raise NotAllowed("you already have an active adoption request") from None
    send_pending_notifications(db, now)                                         # step 6; extension 6a inside
    return get(db, request_id)


def notify(db, request_id, recipient, subject, body, now):
    """Stores a notification. It is sent after the transaction, by send_pending_notifications()."""
    db.execute("INSERT INTO notifications (adoption_request_id, recipient, subject, body, created_at)"
               " VALUES (?, ?, ?, ?, ?)", (request_id, recipient, subject, body, now.isoformat()))


def notify_adopter(db, request_id, subject, now):
    row = db.execute("SELECT a.email, p.name AS pet, r.decision_note FROM adoption_requests r"
                     " JOIN adopters a ON a.id = r.adopter_id JOIN pets p ON p.id = r.pet_id WHERE r.id = ?",
                     (request_id,)).fetchone()
    body = f"Your request to adopt {row['pet']}: {subject.lower()}."
    if row["decision_note"]:
        body += f" Note from the shelter: {row['decision_note']}"
    notify(db, request_id, row["email"], subject, body, now)


def send_pending_notifications(db, now=None):
    """Step 6 of UC2 and its retry. Extension 6a: an e-mail that cannot be sent stays unsent and is tried again."""
    now = now or datetime.now()
    pending = db.execute("SELECT id, recipient, subject, body FROM notifications"
                         " WHERE sent_at IS NULL AND attempts < ? ORDER BY id", (MAX_ATTEMPTS,)).fetchall()
    for row in pending:
        try:
            email_service.send(row["recipient"], row["subject"], row["body"])
        except email_service.ServiceUnavailable:
            with db:
                db.execute("UPDATE notifications SET attempts = attempts + 1 WHERE id = ?", (row["id"],))
            continue
        with db:
            db.execute("UPDATE notifications SET sent_at = ?, attempts = attempts + 1 WHERE id = ?",
                       (now.isoformat(), row["id"]))


def change(db, request_id, event, note=None, now=None):
    """Applies one event to one request: the state machine, its guard and its effects."""
    now = now or datetime.now()
    try:
        with db:
            request = get(db, request_id)
            state = request["status"]
            new_state = next_state(state, event)                                # the state machine decides
            if new_state == state:                                              # an "ignore" cell (F4)
                return request
            if event == "approve" and db.execute(                               # guard, BR-1, finding F2
                    "SELECT 1 FROM adoption_requests WHERE pet_id = ? AND status IN ('Approved', 'Completed')",
                    (request["petId"],)).fetchone():
                raise NotAllowed("another request for this pet is already approved or completed")
            if event == "reject" and not (note or "").strip():                  # BR-4: the adopter is told why
                raise InvalidRequest("a rejection needs a reason in 'note'")
            if event in ("approve", "reject"):
                db.execute("UPDATE adoption_requests SET status = ?, decided_at = ?, decision_note = ?"
                           " WHERE id = ?", (new_state, now.isoformat(), note, request_id))
            else:
                db.execute("UPDATE adoption_requests SET status = ? WHERE id = ?", (new_state, request_id))
            # the effects of the transitions
            if event in ("approve", "reject", "expire"):
                notify_adopter(db, request_id, f"Request {new_state.lower()}", now)
            if event == "handOver":                                             # BR-5
                others = db.execute("SELECT id FROM adoption_requests WHERE pet_id = ? AND status = 'Submitted'",
                                    (request["petId"],)).fetchall()
                for other in others:
                    db.execute("UPDATE adoption_requests SET status = 'Rejected', decided_at = ?,"
                               " decision_note = 'the pet has been adopted' WHERE id = ?",
                               (now.isoformat(), other["id"]))
                    notify_adopter(db, other["id"], "Request rejected", now)
    except sqlite3.IntegrityError:
        # ADR-001: another approval of the same pet was written at the same moment
        raise NotAllowed("another request for this pet is already approved or completed") from None
    send_pending_notifications(db, now)
    return get(db, request_id)


def run_time_events(db, now=None):
    """The time event after(7 days): an approved request whose pet was not handed over expires (BR-3)."""
    now = now or datetime.now()
    overdue = db.execute("SELECT id FROM adoption_requests WHERE status = 'Approved' AND decided_at <= ?",
                         ((now - APPROVAL_PERIOD).isoformat(),)).fetchall()
    for row in overdue:
        change(db, row["id"], "expire", now=now)
