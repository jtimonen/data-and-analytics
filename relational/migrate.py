"""Reopen a populated database and add visit modality without recreating it."""

import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from relational.run import CUTOFF, QUERY, database

BY_MODALITY = """
    SELECT coalesce(modality, 'unknown') AS channel, count(*) AS completed
    FROM visits
    WHERE status = 'completed'
    GROUP BY modality
    ORDER BY channel
"""


def upgrade(db):
    """Take the write lock before reading the version. Retry safely after success."""
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("BEGIN IMMEDIATE")
    with db:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 2:
            return
        if version != 1:
            raise ValueError(f"Unexpected schema version {version}")
        db.execute("""
            ALTER TABLE visits ADD COLUMN modality TEXT
            CHECK (modality IS NULL OR modality IN ('remote', 'in_person'))
        """)
        db.execute("PRAGMA user_version = 2")
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise sqlite3.IntegrityError("Foreign key violation during migration")


def simulate_writers(db):
    """The old and new clients overlap for three days after the July snapshot."""
    with db:
        db.execute("""
            INSERT INTO visits (person_id, specialty, visited_on, status)
            VALUES ('P0082', 'cardiology', '2025-08-01', 'completed')
        """)
        db.execute("""
            INSERT INTO visits (person_id, specialty, visited_on, status, modality)
            VALUES ('P0099', 'cardiology', '2025-08-02', 'completed', 'remote'),
                   ('P0082', 'cardiology', '2025-08-03', 'completed', 'in_person')
        """)


def main():
    with TemporaryDirectory() as folder:
        path = Path(folder) / "clinic.sqlite"
        with database(path) as original:
            baseline = [tuple(row) for row in original.execute(QUERY, CUTOFF)]

        with closing(sqlite3.connect(path)) as db:
            upgrade(db)
            simulate_writers(db)
            if db.execute(QUERY, CUTOFF).fetchall() != baseline:
                raise RuntimeError("The July report changed")
            print(f"July report unchanged ({len(baseline)} discharges)")
            print("Completed visits through 3 August", dict(db.execute(BY_MODALITY)))


if __name__ == "__main__":
    main()
