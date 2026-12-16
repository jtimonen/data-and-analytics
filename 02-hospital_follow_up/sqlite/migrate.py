"""Add optional visit modality to a database created with schema.sql."""

import argparse
from contextlib import closing
from pathlib import Path
import sqlite3

from run import CUTOFF, QUERY, database


def upgrade(db):
    """Apply the schema change and its version number in a single transaction."""
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("BEGIN IMMEDIATE")
    with db:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version not in (1, 2):
            raise ValueError(f"Unexpected schema version {version}")
        columns = [row[1] for row in db.execute("PRAGMA table_info(visits)")]
        expected = ["visit_id", "person_id", "specialty", "visited_on", "status"]
        if version == 2:
            expected.append("modality")
        if columns != expected:
            raise ValueError("Unexpected visits schema")
        if version == 2:
            return False

        db.execute("""
            ALTER TABLE visits ADD COLUMN modality TEXT
            CHECK (modality IS NULL OR modality IN ('remote', 'in_person'))
        """)
        db.execute("""
            CREATE VIEW completed_by_modality AS
            SELECT substr(visited_on, 1, 7) AS month,
                   coalesce(modality, 'unknown') AS channel,
                   count(*) AS completed
            FROM visits
            WHERE status = 'completed'
            GROUP BY month, channel
        """)
        db.execute("PRAGMA user_version = 2")
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise sqlite3.IntegrityError("Foreign key violation during migration")
        return True


def migrate_file(path):
    """Open only an existing database. Never load sample records into it."""
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=rw", uri=True)) as db:
        return upgrade(db)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, help="update this SQLite file in place")
    args = parser.parse_args()
    if args.database is not None:
        print("Applied version 2" if migrate_file(args.database) else "Already at version 2")
        return

    with database() as db:
        before = db.execute(QUERY, CUTOFF).fetchall()
        upgrade(db)
        if db.execute(QUERY, CUTOFF).fetchall() != before:
            raise RuntimeError("The migration changed the rows returned by follow_up.sql")
        print(f"Sample database upgraded. follow_up.sql returned the same {len(before)} rows.")


if __name__ == "__main__":
    try:
        main()
    except (sqlite3.Error, ValueError) as error:
        raise SystemExit(str(error)) from error
