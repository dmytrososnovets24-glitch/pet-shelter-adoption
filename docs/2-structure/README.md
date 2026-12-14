# Lab 2 — Structure and data

## Class diagram (domain model)

```mermaid
classDiagram
    direction LR
    class Adopter {
        name
        email
        phone
    }
    class Pet {
        name
        breed
        birthDate
        description
        adoptionFee
        /age
    }
    class Species {
        name
    }
    class Vaccine {
        name
    }
    class AdoptionRequest {
        createdAt
        homeType : HomeType
        motivation
        decidedAt
        decisionNote
        status : AdoptionRequestStatus
    }
    class Notification {
        recipient
        subject
        body
        createdAt
        sentAt
    }
    class AdoptionRequestStatus {
        <<enumeration>>
        Submitted
        Approved
        Rejected
        Withdrawn
        Completed
        Expired
    }
    class HomeType {
        <<enumeration>>
        HouseWithYard
        HouseWithoutYard
        Apartment
    }
    Adopter "1" -- "0..*" AdoptionRequest : sends
    AdoptionRequest "0..*" -- "1" Pet : is for
    Pet "0..*" -- "1" Species : belongs to
    Pet "0..*" -- "0..*" Vaccine : is vaccinated against
    AdoptionRequest "1" -- "1..*" Notification : is announced by
    AdoptionRequest ..> AdoptionRequestStatus
    AdoptionRequest ..> HomeType
```

How to read it:

- An **Adopter** sends any number of **AdoptionRequests** over time; a request is sent by exactly one adopter.
- An **AdoptionRequest** is for exactly one **Pet**; a pet can get any number of requests (from different people, or
  again after a request expired).
- A **Pet** belongs to exactly one **Species** (cat, dog, rabbit …); a species has any number of pets.
- A **Pet** is vaccinated against any number of **Vaccines** (rabies, distemper …); a vaccine is given to many pets.
- An **AdoptionRequest** is announced by one or more **Notifications**: at least the e-mail to the manager when it is
  submitted (UC2, step 6), then one to the adopter for every decision. A notification belongs to exactly one request.
- `/age` is **derived**: today minus `birthDate`. It is not stored, otherwise it would be wrong a year later.
- `decidedAt` and `decisionNote` stay empty until the manager approves or rejects the request.
- There is **no composition**, on purpose: a pet with a history of requests must not disappear together with its
  species, and a request must stay even if the adopter closes their account (the shelter keeps the history of who
  took which animal).
- There is no class **ShelterManager**: the system remembers nothing about the manager except the address in
  `Notification.recipient`; the manager only acts.

Tested with concrete situations:

| Situation | It must be | The diagram |
|---|---|---|
| An adopter's request for a cat expired, and later they apply for a dog | possible | allows it |
| A request without a pet | impossible | forbids it (`"1" Pet`) |
| A request without any notification | impossible | forbids it (`"1..*" Notification`) |
| Two adopters with *Approved* requests for the same dog | impossible | **allows it** — see the rule below |

A rule that the diagram cannot show: **a pet has at most one *Approved* or *Completed* request** (BR-1).

## ERD

```mermaid
erDiagram
    adopters ||--o{ adoption_requests : sends
    adoption_requests }o--|| pets : "is for"
    pets }o--|| species : "belongs to"
    pets ||--o{ pet_vaccines : "is vaccinated against"
    vaccines ||--o{ pet_vaccines : "is given to"
    adoption_requests ||--|{ notifications : "is announced by"
    adopters {
        integer id PK
        text name
        text email UK
        text phone
    }
    species {
        integer id PK
        text name UK
    }
    pets {
        integer id PK
        integer species_id FK
        text name
        text breed
        text birth_date
        text description
        integer adoption_fee
    }
    vaccines {
        integer id PK
        text name UK
    }
    pet_vaccines {
        integer pet_id PK, FK
        integer vaccine_id PK, FK
    }
    adoption_requests {
        integer id PK
        integer adopter_id FK
        integer pet_id FK
        text created_at
        text home_type
        text motivation
        text decided_at
        text decision_note
        text status
    }
    notifications {
        integer id PK
        integer adoption_request_id FK
        text recipient
        text subject
        text body
        text created_at
        text sent_at
        integer attempts
    }
```

`notifications.attempts` is a technical column: it counts how many times the system has tried to hand the e-mail to the
E-mail Service, so that a broken address is not retried forever. It means nothing in the domain, so it is not in the
class diagram. Dates and times are stored as `text` in the ISO format (`2027-01-31T10:00:00`), because SQLite has no
date type. The adoption fee is stored in whole hryvnias.

## From the class diagram to the ERD

| In the class diagram | In the ERD | Rule used |
|---|---|---|
| class `AdoptionRequest` | table `adoption_requests` | a class becomes a table; its name is plural, lower-case, snake_case |
| — (a class has no identifier) | `id PK` in every table made from a class | a table needs a key, so that other tables can point to a row |
| `Pet.birthDate`, `Pet.adoptionFee` | `pets.birth_date`, `pets.adoption_fee` | an attribute becomes a column; camelCase → snake_case |
| `email` of an adopter, `name` of a species and of a vaccine | `UK` | a value that must not repeat becomes a unique key |
| `Adopter "1" -- "0..*" AdoptionRequest` | `adoption_requests.adopter_id` FK | one-to-many: the foreign key is on the "many" side |
| `AdoptionRequest "0..*" -- "1" Pet` | `adoption_requests.pet_id` FK | one-to-many |
| `Pet "0..*" -- "1" Species` | `pets.species_id` FK | one-to-many |
| `Pet "0..*" -- "0..*" Vaccine` | table `pet_vaccines (pet_id, vaccine_id)` | many-to-many: a join table with a two-column key |
| `AdoptionRequest "1" -- "1..*" Notification` | `notifications.adoption_request_id` FK, `||--|{` | one-to-many with "at least one" on the many side |
| `status : AdoptionRequestStatus`, `homeType : HomeType` | `adoption_requests.status`, `adoption_requests.home_type` | an enumeration becomes a column with a fixed list of values (a `CHECK`) |
| `/age` | — | derived: computed, not stored |

**Rules that the keys cannot enforce — and where they are enforced:**

- *Nobody can apply for an adopted pet* (BR-1, second half): the rule looks at **another** row — whether the pet already
  has a *Completed* request. The function `apply()` in [src/adoption_requests.py](../../src/adoption_requests.py)
  checks it in the same transaction in which it stores the request.
- *Every request has at least one notification* (`1..*`): a foreign key only guarantees that a notification has a
  request. `apply()` inserts the request and the manager's notification in one transaction.
- *The motivation is at least 20 characters long*: a `CHECK` constraint in [src/db.py](../../src/db.py).
- *At most one active request per adopter* (BR-2) and *at most one Approved or Completed request per pet* (BR-1, first
  half): an ordinary unique key cannot say "unique, but only among the rows with these statuses". How they are
  enforced is a decision of its own: [ADR-001 in Lab 4](../4-architecture/README.md).
