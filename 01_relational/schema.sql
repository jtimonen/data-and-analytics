-- SQLite enforces foreign keys per connection. Enable them before BEGIN.
PRAGMA foreign_keys = ON;

CREATE TABLE persons (
    person_id TEXT PRIMARY KEY
) STRICT;

CREATE TABLE specialties (
    specialty TEXT PRIMARY KEY,
    name_fi   TEXT NOT NULL UNIQUE
) STRICT;

-- Canonical ISO dates sort chronologically. Normalizing with +0 days also
-- catches impossible dates such as 2025-02-29. IS rejects failed parses.
CREATE TABLE stays (
    episode_id    TEXT PRIMARY KEY,
    person_id     TEXT NOT NULL REFERENCES persons,
    specialty     TEXT NOT NULL REFERENCES specialties,
    admitted_on   TEXT NOT NULL CHECK (date(admitted_on, '+0 days') IS admitted_on),
    discharged_on TEXT NOT NULL CHECK (date(discharged_on, '+0 days') IS discharged_on),
    destination   TEXT NOT NULL CHECK (destination IN ('home', 'transfer')),
    CHECK (admitted_on <= discharged_on)
) STRICT;

CREATE TABLE visits (
    visit_id   INTEGER PRIMARY KEY,
    person_id  TEXT NOT NULL REFERENCES persons,
    specialty  TEXT NOT NULL REFERENCES specialties,
    visited_on TEXT NOT NULL CHECK (date(visited_on, '+0 days') IS visited_on),
    status     TEXT NOT NULL CHECK (status IN ('completed', 'cancelled'))
) STRICT;

CREATE INDEX stays_timeline ON stays (person_id, admitted_on, episode_id);
CREATE INDEX visits_completed ON visits (person_id, specialty, visited_on)
    WHERE status = 'completed';

PRAGMA user_version = 1;
