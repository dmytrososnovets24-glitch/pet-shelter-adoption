# AI log

## Lab 1 — 14.12.2026

| | |
|---|---|
| **Tool** | Claude |
| **What I asked** | I gave it my first version of the system description, the business rules, `use-case-diagram.puml` and the specification of UC2 Apply for Adoption, and asked it to check them against the checklist of Lab 1 and the four classic mistakes. |
| **What I accepted** | Split extension 4 into three separate ones (4a wrong data, 4b active request, 4c pet adopted) and added 6a for the E-mail Service. Added the "Words used above" section, because "active request" and "adopted pet" could be read in two ways. I rendered the diagram again on the PlantUML server and compared it with the code. |
| **What I rejected, and why** | It suggested a use case "Log in" for both actors. I rejected it: nobody comes to the shelter's system just to log in, so it is the precondition of UC2. It also suggested "Edit Pet" and "Delete Pet" — that is a CRUD list; "Publish Pet" is the real goal of the manager. |
