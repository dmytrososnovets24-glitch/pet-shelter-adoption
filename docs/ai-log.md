# AI log

## Lab 1 — 14.12.2026

| | |
|---|---|
| **Tool** | Claude |
| **What I asked** | I gave it my first version of the system description, the business rules, `use-case-diagram.puml` and the specification of UC2 Apply for Adoption, and asked it to check them against the checklist of Lab 1 and the four classic mistakes. |
| **What I accepted** | Split extension 4 into three separate ones (4a wrong data, 4b active request, 4c pet adopted) and added 6a for the E-mail Service. Added the "Words used above" section, because "active request" and "adopted pet" could be read in two ways. I rendered the diagram again on the PlantUML server and compared it with the code. |
| **What I rejected, and why** | It suggested a use case "Log in" for both actors. I rejected it: nobody comes to the shelter's system just to log in, so it is the precondition of UC2. It also suggested "Edit Pet" and "Delete Pet" — that is a CRUD list; "Publish Pet" is the real goal of the manager. |

## Lab 2 — 14.12.2026

| | |
|---|---|
| **Tool** | Claude |
| **What I asked** | I gave it my class diagram, the ERD and the mapping table and asked it to check the multiplicities against the crow's feet, and whether every one-to-many and many-to-many is mapped correctly. |
| **What I accepted** | It found that my first ERD had `adoption_requests ||--o{ notifications` while the class diagram says `"1..*"`; I changed it to `||--|{`. It also noticed that I had stored `age` in `pets`; I made `/age` derived and removed the column. I checked both diagrams in the Mermaid Live Editor and on GitHub. |
| **What I rejected, and why** | It proposed a class `ShelterManager` with a name and an e-mail. I rejected it: the system remembers nothing about the manager except an address to send e-mails to. It also proposed to make `Pet` *composed* of `Vaccine`s; that is wrong — a vaccine exists without any particular pet. |

## Lab 3 — 14.12.2026

| | |
|---|---|
| **Tool** | Claude |
| **What I asked** | I gave it my sequence diagram of UC2, the state machine and my state-event table, and asked it to find cells where the table and the diagram disagree, and messages without a reply. |
| **What I accepted** | It pointed out that the call to the E-mail Service had no reply in the branch where the service is down; I added `error or timeout` and the update of `attempts`. It asked what happens when an adopter comes after the 7 days — this became finding F3. I checked every cell of the table against the diagram once more myself. |
| **What I rejected, and why** | It suggested a separate state *Reserved* for a pet. I rejected it: the pet has no life cycle of its own in my models — "reserved" just means "has an *Approved* request", and a second state machine would have to be kept in step with the first one. It also wanted to make `withdraw` in *Withdrawn* an error; I decided to ignore it (F4), because the adopter already got what they wanted. |
