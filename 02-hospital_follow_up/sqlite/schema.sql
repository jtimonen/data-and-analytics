PRAGMA foreign_keys = ON;

-- Canonical timestamps sort chronologically in both timeline indexes.
CREATE TABLE admissions (
    subject_id           TEXT NOT NULL,
    hadm_id              TEXT PRIMARY KEY,
    admittime            TEXT NOT NULL CHECK (datetime(admittime, '+0 seconds') IS admittime),
    dischtime            TEXT NOT NULL CHECK (datetime(dischtime, '+0 seconds') IS dischtime),
    discharge_location   TEXT,
    hospital_expire_flag INTEGER NOT NULL CHECK (hospital_expire_flag IN (0, 1)),
    CHECK (admittime <= dischtime),
    UNIQUE (subject_id, hadm_id)
) STRICT;

CREATE TABLE edstays (
    subject_id TEXT NOT NULL,
    hadm_id    TEXT,
    stay_id    TEXT PRIMARY KEY,
    intime     TEXT NOT NULL CHECK (datetime(intime, '+0 seconds') IS intime),
    -- An ED visit can end without admission. A recorded link must match the patient.
    FOREIGN KEY (subject_id, hadm_id) REFERENCES admissions(subject_id, hadm_id)
) STRICT;

CREATE INDEX admission_times ON admissions(subject_id, admittime, hadm_id);
CREATE INDEX ed_times ON edstays(subject_id, intime, stay_id, hadm_id);
PRAGMA user_version = 1;
