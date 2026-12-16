"""Backfill arrival transport in a saved SQLite database from its original ED extract."""

import argparse
from contextlib import closing
import csv
from pathlib import Path
import sqlite3

if __package__:
    from .run import EDSTAYS, records
else:
    from run import EDSTAYS, records


def upgrade(db, input_dir):
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("BEGIN IMMEDIATE")
    with db:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        columns = [row[1] for row in db.execute("PRAGMA table_info(edstays)")]
        if version == 2 and columns == EDSTAYS.split(",") + ["arrival_transport"]:
            return False
        if version != 1 or columns != EDSTAYS.split(","):
            raise ValueError("Unexpected database version or ED schema")

        # A duplicate, missing or mismatched stay makes the entire migration unsafe.
        db.execute("""CREATE TEMP TABLE arrivals (
            subject_id TEXT, hadm_id TEXT, stay_id TEXT PRIMARY KEY, intime TEXT,
            arrival_transport TEXT
        ) STRICT""")
        loaded = db.executemany("INSERT INTO arrivals VALUES (?,?,?,?,?)",
                                records(input_dir, "edstays", EDSTAYS + ",arrival_transport"))
        db.execute("ALTER TABLE edstays ADD COLUMN arrival_transport TEXT")
        matched = db.execute("""
            UPDATE edstays AS e SET arrival_transport = a.arrival_transport
            FROM arrivals AS a
            WHERE a.stay_id = e.stay_id AND a.subject_id = e.subject_id
              AND a.hadm_id IS e.hadm_id AND a.intime = e.intime
        """)
        total = db.execute("SELECT count(*) FROM edstays").fetchone()[0]
        if loaded.rowcount != total or matched.rowcount != total:
            raise ValueError("Supply the original ED extract for this database")
        db.execute("DROP TABLE temp.arrivals")
        db.execute("PRAGMA user_version = 2")
        return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--input-dir", type=Path, required=True)
    args = parser.parse_args()
    uri = args.database.resolve().as_uri() + "?mode=rw"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        print("Applied version 2" if upgrade(db, args.input_dir) else "Already at version 2")


if __name__ == "__main__":
    try:
        main()
    except (OSError, sqlite3.Error, csv.Error, ValueError) as error:
        raise SystemExit(str(error)) from error
