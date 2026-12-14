# Lab 3 — Behavior

## Sequence diagram: UC2 Apply for Adoption

```mermaid
sequenceDiagram
    actor Adopter
    participant Web as Web App
    participant API
    participant DB as Database
    participant Mail as E-mail Service

    Note over Adopter,Web: the chosen pet is on the screen (steps 1–2)
    Adopter->>Web: apply(pet, home type, motivation)
    Web->>API: POST /adoption-requests
    alt the home type is missing or the motivation is too short (4a)
        API-->>Web: 400 Bad Request, with the reason
        Web-->>Adopter: shows what is missing
    else the data is complete
        API->>DB: read the adopter's active request and the pet's Completed request
        DB-->>API: rows
        alt the adopter already has an active request (4b)
            API-->>Web: 409 Conflict, with the existing request
            Web-->>Adopter: shows the existing request
        else the pet has been adopted (4c)
            API-->>Web: 409 Conflict, with the reason
            Web-->>Adopter: shows that the pet has been adopted
        else the request is allowed
            API->>DB: insert the request (Submitted) and the notification for the manager
            DB-->>API: saved
            API->>Mail: send e-mail(manager, "New adoption request")
            alt the E-mail Service answers
                Mail-->>API: accepted
                API->>DB: update the notification (sent at)
                DB-->>API: saved
            else the E-mail Service does not answer (6a)
                Mail-->>API: error or timeout
                API->>DB: update the notification (attempts + 1)
                DB-->>API: saved
            end
            API-->>Web: 201 Created, with the request
            Web-->>Adopter: shows the request and its status
        end
    end
```

How it follows the use case ([UC2](../1-requirements/README.md#use-case-specification-uc2-apply-for-adoption)):

| Use case | In the diagram |
|---|---|
| steps 1–2: the adopter chooses a pet, the system shows it | not drawn, as the note at the top says; the data comes from `GET /pets` (UC1 Browse Pets) |
| step 3: the adopter submits the request | `apply`, `POST /adoption-requests` |
| step 4 and extension 4a: the data is checked | the first branch of the outer `alt`: 400 Bad Request; the request does not reach the database |
| step 4 and extensions 4b, 4c: the adopter and the pet are checked | the read of the active and the *Completed* requests; the first two branches of the inner `alt`: 409 Conflict |
| step 5: store the request | `insert the request (Submitted) and the notification` — in one transaction |
| step 6: notify the manager | `send e-mail`, then `update the notification (sent at)` |
| extension 6a: the E-mail Service does not answer | the second branch of the last `alt`: the notification stays unsent, `attempts + 1`; it is sent again before the API handles its next request, at most 5 attempts in all (found in [Lab 5](../5-build/README.md#code-against-the-models), row 5) |
| step 7: show the request | 201 Created, `shows the request and its status` |

**Web App**, **API** and **Database** are the containers of the [C4 model](../4-architecture/README.md); **Adopter** is
one of its persons, and **E-mail Service** is its external system.

## State machine: AdoptionRequest

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Submitted : apply / notify manager
    Submitted --> Approved : approve [the pet has no Approved or Completed request] / notify adopter
    Submitted --> Rejected : reject / notify adopter
    Submitted --> Withdrawn : withdraw
    Approved --> Completed : handOver / reject the other Submitted requests for the pet
    Approved --> Rejected : reject / notify adopter
    Approved --> Withdrawn : withdraw
    Approved --> Expired : after(7 days) / notify adopter
    Withdrawn --> Withdrawn : withdraw
    Completed --> [*]
    Rejected --> [*]
    Withdrawn --> [*]
    Expired --> [*]
```

The states are the values of `AdoptionRequestStatus` in the [class diagram](../2-structure/README.md). A transition
reads `trigger [guard] / effect`. `after(7 days)` fires when seven days have passed since the request was approved
(`decidedAt`) and the pet has not been handed over.

## State-event table

**→ State** — a transition; **refuse** — the user gets an error, nothing changes; **ignore** — nothing changes, no error;
**n/a** — the event cannot occur in this state. The event `apply` creates the request, so it has no column.

| State \ Event | approve | reject | withdraw | handOver | after(7 days) |
|---|---|---|---|---|---|
| **Submitted** | → Approved / notify adopter, if the pet has no Approved or Completed request; else refuse (F2) | → Rejected / notify adopter | → Withdrawn | refuse (F3) | n/a |
| **Approved** | refuse | → Rejected / notify adopter (F1) | → Withdrawn | → Completed / reject the other Submitted requests | → Expired / notify adopter |
| **Rejected** | refuse | refuse | refuse | refuse | n/a |
| **Withdrawn** | refuse | refuse | ignore (F4) | refuse | n/a |
| **Completed** | refuse | refuse | refuse | refuse | n/a |
| **Expired** | refuse | refuse | refuse | refuse (F3) | n/a |

The 7-day timer runs only in *Approved*.

## Findings

| # | Cell | What the table showed | Decision |
|---|---|---|---|
| **F1** | Approved × reject | My first diagram had no way out of *Approved* except the hand-over. But the manager visits the home after approving, and sometimes learns there that dogs are not allowed in the building. Then the pet would stay "reserved" for 7 days for nothing. | The manager can reject an *Approved* request; the adopter gets an e-mail with the reason, and the pet can be approved for the next adopter at once. New transition `Approved → Rejected`, rule BR-4. |
| **F2** | Submitted × approve | Three families apply for the same puppy. Without a condition the manager could approve two of them, and both would come for one dog. | The guard `[the pet has no Approved or Completed request]`, rule BR-1. The database enforces it as well — see [ADR-001](../4-architecture/README.md). |
| **F3** | Submitted × handOver, Expired × handOver | An adopter whose request expired comes on day 8. If the hand-over were allowed, an *Expired* request would suddenly be *Completed*, and the guard of `approve` would be skipped — someone else may already be approved for this pet. | Refuse. A hand-over is possible only from *Approved*. The adopter sends a new request, which goes through `approve` and its guard again. Rule BR-3. |
| **F4** | Withdrawn × withdraw | The adopter presses "withdraw" twice, or the Web App repeats a request after a timeout. An error would scare the adopter, although what they wanted has already happened. | *Ignore*: the request stays *Withdrawn*, no error. In the diagram this is `Withdrawn → Withdrawn : withdraw`. |

## Tests that follow from the model

| Test | Events | Expected | Covers |
|---|---|---|---|
| TC1 | apply (A), apply (B, same pet), approve A, handOver A | A is Completed, B is Rejected, the pet is adopted | the main path, BR-5 |
| TC2 | apply, approve, 7 days pass, handOver | Expired, then the hand-over is refused | the time event, F3 |
| TC3 | apply (A), apply (B, same pet), approve A, approve B | the second approval is refused, B stays Submitted | F2 |
| TC4 | apply (A), apply (B, same pet), approve A, reject A, approve B | A is Rejected, B is Approved | F1 |
| TC5 | apply, withdraw, withdraw | Withdrawn, the second withdraw changes nothing | F4 |
| TC6 | apply, handOver | refused, stays Submitted | F3 |

They are automated in [tests/test_state_machine.py](../../tests/test_state_machine.py).
