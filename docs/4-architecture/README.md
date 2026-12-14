# Lab 4 — Architecture

The model is one text file: [workspace.dsl](workspace.dsl) (Structurizr DSL). Both pictures below are **views of that one
model** — the views `context` and `containers` defined in it.

## System context view

![System context view](context.svg)

## Container view

![Container view](containers.svg)

| Container | Technology | What it is responsible for |
|---|---|---|
| **Web App** | HTML, JavaScript | the pages for adopters and for the shelter manager; no business rules |
| **API** | Python | every business rule: who may apply for which pet, the life cycle of an adoption request, the 7-day timer, the e-mails to the E-mail Service and their retries |
| **Database** | SQLite | everything the system must remember: adopters, species, pets, vaccines, adoption requests, notifications — and the two "only one" rules of ADR-001 |

The persons and the external system are the actors of [Lab 1](../1-requirements/README.md) with the same names. The
participants **Web App**, **API** and **Database** of the [sequence diagram](../3-behavior/README.md) are the containers
here, and every message of that diagram travels along one of the relationships: `POST /adoption-requests` along
*Web App → API* (JSON/HTTP), the reads and writes along *API → Database* (SQL), `send e-mail` along
*API → E-mail Service* (SMTP).

## ADR-001 — The "only one" rules are enforced by the database with partial unique indexes

**Status:** accepted

**Context.** Two business rules say "at most one": an adopter has at most one *active* request (BR-2), and a pet has at
most one *Approved* or *Completed* request (BR-1, guard of `approve` in the [state machine](../3-behavior/README.md)).
The API checks both before it writes (UC2, step 4). But a check in the code and the write that follows it are two
separate steps: two browser tabs of one adopter, or two clicks of the manager on "approve" for two families, can pass
the check at the same moment, and then both writes succeed. An ordinary unique key on `adoption_requests.adopter_id`
or `pet_id` does not help either: an adopter *may* have many requests over the years — only not two *active* ones.

**Decision.** The Database keeps both rules itself, with two **partial unique indexes** on `adoption_requests`:

```sql
CREATE UNIQUE INDEX one_active_request_per_adopter ON adoption_requests (adopter_id)
  WHERE status IN ('Submitted', 'Approved');
CREATE UNIQUE INDEX one_approved_request_per_pet ON adoption_requests (pet_id)
  WHERE status IN ('Approved', 'Completed');
```

The API still checks first, because only the check can give a friendly answer (for example, show the adopter their
existing request, extension 4b). If the check is passed by two requests at once, the second write is refused by the
index, and the API turns that refusal into the same `409 Conflict`.

**Consequences.**

- ✓ The rule holds whatever writes to the database — the API, a second copy of the API, a script of the manager, or a
  bug in a new use case.
- ✓ No transaction has to lock the whole table, and a slow request does not block the others.
- ✓ The rule is visible in one line of the schema, next to the table it protects.
- ✗ The rule now lives in two places: in the check of the API (for the message) and in the index (for the guarantee).
  When a rule changes — for example, when a third status becomes "active" — both must be changed.
- ✗ Partial indexes are not standard SQL. SQLite and PostgreSQL have them, but a move to another database may need
  another solution.
- ✗ The API must recognize the database error (`IntegrityError`) and translate it into a clear message; a raw error
  would tell the adopter nothing.

**Alternatives that were rejected.** *Only a check in the API, in a transaction that locks the database
(`BEGIN IMMEDIATE`)*: simple, but correct only as long as every write goes through this one function, and SQLite then
lets only one request write at a time. *A column `status` on `pets` ("Available", "Reserved", "Adopted")*: one more state
machine that has to be kept in step with the requests; the same fact would be stored twice, and sooner or later the two
would disagree.

**Where it is visible in the models.** The two rules that the [ERD](../2-structure/README.md) cannot show and that point
here; the guard of `approve` in the [state machine](../3-behavior/README.md#state-machine-adoptionrequest) and finding
F2; the container **Database**, which is responsible for "the two only-one rules"; `SCHEMA` in [src/db.py](../../src/db.py).
