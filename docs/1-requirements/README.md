# Lab 1 — Requirements

## Use case diagram

![Use case diagram of ShelterAdopt](use-case-diagram.svg)

Source: [use-case-diagram.puml](use-case-diagram.puml)

| Actor | Kind | What they want from the system |
|---|---|---|
| **Adopter** | primary, a person | find a pet that suits their home, ask to adopt it, withdraw the request if their plans change |
| **Shelter Manager** | primary, a person | publish the pets that are ready for a new home, decide on adoption requests, hand the pet over to its new owner |
| **E-mail Service** | supporting, an external system | the system uses it to tell the manager about a new request (UC2) and the adopter about the decision (UC5) |

## Use case specification: UC2 Apply for Adoption

| Field | Content |
|---|---|
| **Primary actor** | Adopter |
| **Level** | user goal |
| **Precondition** | The adopter is signed in. |
| **Success guarantee** | An adoption request with the status *Submitted* is stored for this adopter and this pet, with the adopter's type of home and motivation. A notification for the shelter manager is stored and will be sent. |

**Main success scenario**

1. Adopter chooses a pet from the list of pets that can be adopted.
2. System shows the pet's species, breed, age, description, vaccinations and adoption fee.
3. Adopter says what kind of home they have, writes why they want this pet and submits the request.
4. System checks that the type of home is given and the motivation is at least 20 characters long, that the adopter has no other active request, and that the pet has not been adopted.
5. System stores the adoption request with the status *Submitted*.
6. System notifies the shelter manager by e-mail.
7. System shows the adopter the request and its status.

**Extensions**

- **4a.** The type of home is missing, or the motivation is shorter than 20 characters:
  System says what is missing and stores nothing. The use case continues at step 3.
- **4b.** The adopter already has an active request (*Submitted* or *Approved*):
  System refuses the new request and shows the existing one. The use case ends.
- **4c.** The pet has been adopted in the meantime:
  System says so and stores nothing. The use case continues at step 1.
- **6a.** The E-mail Service does not answer:
  System keeps the request and the unsent notification, and sends the e-mail later. The use case continues at step 7.

**Words used above.** *Active request* — *Submitted* or *Approved*. *Adopted pet* — a pet that has a *Completed*
adoption request. *Type of home* — a house with a yard, a house without a yard, or an apartment. *Pets that can be
adopted* — all pets that are not adopted yet; a pet with an *Approved* request is shown as "reserved", and people can
still apply for it in case the approved adopter does not come.
