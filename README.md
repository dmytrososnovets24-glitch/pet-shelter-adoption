# ShelterAdopt

ShelterAdopt is a small web system for one city animal shelter: people who want to take a cat or a dog home find a pet
and send an adoption request, and the shelter manager decides on the requests and hands the pets over. Today requests
come by phone, in a messenger and on paper forms, and the manager keeps them in a notebook: sometimes one dog is
promised to two families, and sometimes a family is approved, never comes for the pet, and the pet waits for weeks
while other people are told that it is "already taken".

| | |
|---|---|
| **Author** | Sosnovets Dmytro, IPZ-33 |
| **Roles** | Adopter, Shelter Manager |
| **Main use case** | UC2 Apply for Adoption |
| **Entity with a life cycle** | AdoptionRequest: Submitted → Approved → Completed; also Rejected, Withdrawn or Expired |
| **External system** | E-mail Service (simulated in the code: nothing leaves the computer, its answer is decided by a test) |

## Labs

| Lab | What is in it | Page |
|---|---|---|
| 1 — Requirements | use case diagram; specification of UC2 | [docs/1-requirements](docs/1-requirements/README.md) |
| 2 — Structure and data | class diagram; ERD; how one maps to the other | [docs/2-structure](docs/2-structure/README.md) |
| 3 — Behavior | sequence diagram of UC2; state machine of AdoptionRequest with its state-event table | [docs/3-behavior](docs/3-behavior/README.md) |
| 4 — Architecture | C4 model: system context and container views; one decision record | [docs/4-architecture](docs/4-architecture/README.md) |
| 5 — Build and check | the code of UC2, its tests, and the code compared with the models | [docs/5-build](docs/5-build/README.md) |

How AI was used: [docs/ai-log.md](docs/ai-log.md).

## Run the code

Python 3.10 or newer; nothing else to install.

```bash
python src/api.py
```

```bash
python -m unittest discover -s tests -v
```

Example requests: [docs/5-build](docs/5-build/README.md#how-to-run-it).

## Business rules

| # | Rule |
|---|---|
| BR-1 | A pet has at most one adoption request that is *Approved* or *Completed*. Once a request is *Completed*, the pet is adopted and nobody can apply for it any more. |
| BR-2 | An adopter has at most one *active* adoption request — one that is *Submitted* or *Approved*. |
| BR-3 | An approved request must be completed — the pet handed over — within 7 days after the approval. Otherwise it expires, and the pet can be approved for another adopter. An expired request cannot be completed; the adopter applies again. |
| BR-4 | The manager can reject a request while it is *Submitted* or *Approved* (for example, when the home visit fails). The adopter is told the reason by e-mail. |
| BR-5 | When a pet is handed over, the other *Submitted* requests for this pet are rejected automatically, with the note "the pet has been adopted". |
| BR-6 | An adopter can withdraw their request while it is *Submitted* or *Approved*. |
