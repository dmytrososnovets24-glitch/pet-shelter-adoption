# Lab 5 — Build and check

## What was built

One vertical slice — the main use case **UC2 Apply for Adoption**, from a request to the API down to the database and
the E-mail Service — plus the whole life cycle of an adoption request (approve, reject, withdraw, hand over, the 7-day
time event).

| File | What it is | Model it follows |
|---|---|---|
| [src/api.py](../../src/api.py) | the **API** container: turns an HTTP request into a call, and a result into an answer | the [sequence diagram](../3-behavior/README.md), the [C4 containers](../4-architecture/README.md) |
| [src/adoption_requests.py](../../src/adoption_requests.py) | the business rules, `apply()` and the state machine — **one table of transitions** | the [specification of UC2](../1-requirements/README.md), the [state machine](../3-behavior/README.md#state-machine-adoptionrequest) |
| [src/db.py](../../src/db.py) | the **Database** container: the tables, the two partial unique indexes and the demo data | the [ERD](../2-structure/README.md#erd), [ADR-001](../4-architecture/README.md) |
| [src/email_service.py](../../src/email_service.py) | a stand-in for the external **E-mail Service** | the [C4 containers](../4-architecture/README.md) |
| [tests/](../../tests/) | 16 automated tests | UC2 with its extensions 4a, 4b, 4c, 6a; the state-event table; TC1–TC6 of Lab 3; ADR-001 |

## How to run it

Python 3.10 or newer; no libraries to install. On macOS and Linux, `python` may be called `python3`. Run the commands from
the main folder of the repository.

Start the API (the first start creates `shelter.db` with three adopters and three pets):

```bash
python src/api.py
```

In a second terminal, play through the use case. The `curl` commands are written for Git Bash, macOS and Linux:
PowerShell handles the quotes inside the JSON differently.

The pets that can be adopted (steps 1–2):

```bash
curl http://localhost:8000/pets
```

Adopter 1 applies for Rex, pet 2 (steps 3–7) — the answer is **201 Created**:

```bash
curl -X POST http://localhost:8000/adoption-requests -H "Content-Type: application/json" -d '{"adopterId": 1, "petId": 2, "homeType": "HouseWithYard", "motivation": "We have a big yard and two children who love dogs."}'
```

```json
{
  "id": 1,
  "adopterId": 1,
  "petId": 2,
  "createdAt": "2026-12-14T19:21:52.145960",
  "homeType": "HouseWithYard",
  "motivation": "We have a big yard and two children who love dogs.",
  "decidedAt": null,
  "decisionNote": null,
  "status": "Submitted",
  "unsentNotifications": 0
}
```

`unsentNotifications: 0` — the e-mail to the manager was handed to the E-mail Service (step 6).

The same adopter applies for Luna, pet 3, while the first request is still active (extension 4b) — the answer is
**409 Conflict**, the existing request is shown, and nothing is stored:

```bash
curl -X POST http://localhost:8000/adoption-requests -H "Content-Type: application/json" -d '{"adopterId": 1, "petId": 3, "homeType": "HouseWithYard", "motivation": "Luna would be a great friend for Rex."}'
```

```json
{
  "error": "you already have an active adoption request",
  "existingRequest": {
    "id": 1,
    "status": "Submitted",
    "...": "the rest of the request"
  }
}
```

A motivation that is too short (extension 4a) — **400 Bad Request**:

```bash
curl -X POST http://localhost:8000/adoption-requests -H "Content-Type: application/json" -d '{"adopterId": 2, "petId": 2, "homeType": "Apartment", "motivation": "I like dogs"}'
```

```json
{
  "error": "the motivation must be at least 20 characters long"
}
```

The manager decides (UC5, UC6) — each answer is **200 OK** with the new status:

```bash
curl -X POST http://localhost:8000/adoption-requests/1/approve
```

```bash
curl -X POST http://localhost:8000/adoption-requests/1/handOver
```

Stop the program (Ctrl+C), start it again and check that the request is still there:

```bash
curl http://localhost:8000/adoption-requests/1
```

To play extension 6a, start the API with the E-mail Service "down" (Git Bash): `EMAIL_SERVICE_DOWN=1 python src/api.py`.
A new request is still stored with `201`, but `unsentNotifications` is `1`; after a normal restart the e-mail is sent
before the next request is handled.

Run the tests:

```bash
python -m unittest discover -s tests -v
```

```text
Ran 16 tests in 0.964s

OK
```

## The state machine in the code

The whole life cycle is decided in one place — the table `TRANSITIONS` in
[src/adoption_requests.py](../../src/adoption_requests.py), read by the function `next_state()`:

```python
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
```

Every pair that is not in the table — the *refuse* and *n/a* cells — is refused. The test `test_every_cell` checks all
30 cells of the state-event table. The guard of `approve` and the effects (the e-mails, the automatic rejections of
BR-5) are in the function `change()`.

## Code against the models

**Convergence** — the code is as designed. **Divergence** — the code has something the models do not, or has it
differently. **Absence** — the models have something the code does not.

| # | In the models | In the code | Verdict | Decision |
|---|---|---|---|---|
| 1 | Lab 2: class `AdoptionRequest`, table `adoption_requests`, the six states of `AdoptionRequestStatus` | table `adoption_requests`, `POST /adoption-requests`, the same six names in the `CHECK` of `db.py` and in `TRANSITIONS` | convergence | — |
| 2 | Lab 2: the ERD — seven tables, their keys, `UK` and the join table `pet_vaccines` | `SCHEMA` in `db.py`: the same tables, columns, foreign and unique keys; `/age` is computed by `age_in_years()` and not stored | convergence | — |
| 3 | Lab 3: the state machine — its transitions, the guard of `approve`, the effects | the same transitions in `TRANSITIONS`; the guard and the effects are in `change()` | convergence | — |
| 4 | Lab 3: the time event `after(7 days)` | the event is called `expire`; there is no timer — `run_time_events()` is called at the start of every request to the API | divergence | **accept:** `after(…)` is UML notation, and a comment links the names. Nobody sees an overdue *Approved* request, because it expires before the request is handled; the price is that without requests the status in the database is out of date |
| 5 | Lab 3: the sequence diagram — after the e-mail fails, "it is sent again later" (6a), but the diagram does not say when | `send_pending_notifications()` runs before every request to the API and gives up after `MAX_ATTEMPTS = 5` | divergence | **fixed the model:** the row of extension 6a in the table under the [sequence diagram](../3-behavior/README.md) now says that the e-mail is sent again before the next request is handled; the limit of 5 attempts is the reason for `notifications.attempts` in the ERD |
| 6 | Lab 3: BR-4 — the adopter is told *the reason* of a rejection | `change()` refuses `reject` without a `note` with `400`; the state machine has no guard for it | divergence | **accept:** it is a check of the input, like extension 4a, not a condition on the state; the state-event table stays as it is |
| 7 | Lab 4: ADR-001 — the two partial unique indexes | `one_active_request_per_adopter` and `one_approved_request_per_pet` in `db.py`; `apply()` and `change()` turn `IntegrityError` into `409`; tested in `DatabaseKeepsTheOnlyOneRules` | convergence | — |
| 8 | Lab 1: UC4 Publish Pet | not built, pets exist only as demo data | absence | **accept:** the slice is UC2. UC5 and UC6 are reachable through `/approve`, `/reject`, `/handOver`, because the life cycle cannot be tested without them |
| 9 | Lab 1: the precondition of UC2 — the adopter is signed in | no sign-in, `adopterId` comes in the request; nothing checks that only the manager calls `/approve` | absence | **accept for this study version only:** today anybody can apply in anybody's name and approve any request |
| 10 | Lab 4: the container **Web App** | not built, `curl` and the tests play its role | absence | **accept:** one slice through the API first |
| 11 | Lab 4: **E-mail Service** — an external system over SMTP | the stand-in `email_service.py`; it only accepts or refuses an e-mail | absence | **accept:** the external system may be simulated in Lab 5; a real one needs an SMTP server and its address in a configuration file, not in the code |

**What the comparison showed.** The names, tables, states and rules agree in the models and in the code; the two
"only one" rules hold even for writes that skip the code (row 7). One gap was fixed in the model (row 5): the sequence
diagram did not say when an unsent e-mail is tried again. Two differences were accepted (rows 4 and 6), and four
things are not built yet (rows 8–11); the most important of them is the sign-in, without which the roles of the use
case diagram are not separated at all.
