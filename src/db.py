"""The Database container of ShelterAdopt: one SQLite file.

The tables are the ERD of docs/2-structure: same names, same keys.
The two partial unique indexes at the end are ADR-001 of docs/4-architecture.
"""
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS adopters (
  id                  INTEGER PRIMARY KEY,
  name                TEXT NOT NULL,
  email               TEXT NOT NULL UNIQUE,
  phone               TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS species (
  id                  INTEGER PRIMARY KEY,
  name                TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS pets (
  id                  INTEGER PRIMARY KEY,
  species_id          INTEGER NOT NULL REFERENCES species (id),         -- exactly 1 species
  name                TEXT NOT NULL,
  breed               TEXT NOT NULL,
  birth_date          TEXT NOT NULL,
  description         TEXT NOT NULL,
  adoption_fee        INTEGER NOT NULL CHECK (adoption_fee >= 0)        -- whole hryvnias
);
CREATE TABLE IF NOT EXISTS vaccines (
  id                  INTEGER PRIMARY KEY,
  name                TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS pet_vaccines (                               -- many-to-many: Pet "is vaccinated against" Vaccine
  pet_id              INTEGER NOT NULL REFERENCES pets (id),
  vaccine_id          INTEGER NOT NULL REFERENCES vaccines (id),
  PRIMARY KEY (pet_id, vaccine_id)
);
CREATE TABLE IF NOT EXISTS adoption_requests (
  id                  INTEGER PRIMARY KEY,
  adopter_id          INTEGER NOT NULL REFERENCES adopters (id),        -- exactly 1 adopter
  pet_id              INTEGER NOT NULL REFERENCES pets (id),            -- exactly 1 pet
  created_at          TEXT NOT NULL,
  home_type           TEXT NOT NULL CHECK (home_type IN ('HouseWithYard', 'HouseWithoutYard', 'Apartment')),
  motivation          TEXT NOT NULL CHECK (length(motivation) >= 20),
  decided_at          TEXT,
  decision_note       TEXT,
  status              TEXT NOT NULL CHECK (status IN
                        ('Submitted', 'Approved', 'Rejected', 'Withdrawn', 'Completed', 'Expired'))
);
CREATE TABLE IF NOT EXISTS notifications (
  id                  INTEGER PRIMARY KEY,
  adoption_request_id INTEGER NOT NULL REFERENCES adoption_requests (id),  -- exactly 1 request
  recipient           TEXT NOT NULL,
  subject             TEXT NOT NULL,
  body                TEXT NOT NULL,
  created_at          TEXT NOT NULL,
  sent_at             TEXT,                                             -- empty: not sent yet (extension 6a)
  attempts            INTEGER NOT NULL DEFAULT 0
);

-- ADR-001: the "only one" rules are kept by the database itself
CREATE UNIQUE INDEX IF NOT EXISTS one_active_request_per_adopter ON adoption_requests (adopter_id)
  WHERE status IN ('Submitted', 'Approved');                            -- BR-2
CREATE UNIQUE INDEX IF NOT EXISTS one_approved_request_per_pet ON adoption_requests (pet_id)
  WHERE status IN ('Approved', 'Completed');                            -- BR-1
"""

DEMO_DATA = """
INSERT INTO adopters (id, name, email, phone) VALUES
  (1, 'Olena Demo',  'olena@adopter.example',  '+380000000011'),
  (2, 'Taras Demo',  'taras@adopter.example',  '+380000000012'),
  (3, 'Marta Demo',  'marta@adopter.example',  '+380000000013');
INSERT INTO species (id, name) VALUES (1, 'Cat'), (2, 'Dog');
INSERT INTO vaccines (id, name) VALUES (1, 'Rabies'), (2, 'Distemper'), (3, 'Panleukopenia');
INSERT INTO pets (id, species_id, name, breed, birth_date, description, adoption_fee) VALUES
  (1, 1, 'Barsik', 'mixed',            '2023-04-02', 'A calm grey cat who likes to sleep on windowsills.', 300),
  (2, 2, 'Rex',    'German Shepherd',  '2021-09-15', 'A big friendly dog, needs long walks every day.',    500),
  (3, 2, 'Luna',   'mixed',            '2025-06-20', 'A playful puppy, good with children.',              500);
INSERT INTO pet_vaccines (pet_id, vaccine_id) VALUES (1, 1), (1, 3), (2, 1), (2, 2), (3, 2);
"""


def connect(path="shelter.db", demo_data=False):
    """Opens the database, creates the tables if they are missing, and optionally fills in demo data."""
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")            # SQLite checks foreign keys only when asked to
    db.executescript(SCHEMA)
    if demo_data and db.execute("SELECT COUNT(*) FROM pets").fetchone()[0] == 0:
        db.executescript(DEMO_DATA)
    return db
