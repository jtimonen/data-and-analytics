"""Reproduce the two fictional follow-up histories in an in-memory database."""

import argparse
import csv
import sqlite3
import sys
from contextlib import closing, contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
QUERY = (HERE / "follow_up.sql").read_text(encoding="utf-8")
CUTOFF = {"observed_through": "2025-07-30"}


@contextmanager
def database(path=":memory:"):
    """Create a fresh version 1 database and load the fictional histories."""
    with closing(sqlite3.connect(path)) as db:
        db.row_factory = sqlite3.Row
        for script in ("schema.sql", "sample.sql"):
            db.executescript((HERE / script).read_text(encoding="utf-8"))
        yield db


def episodes():
    """Return one record per eligible home discharge for comparison with Spark."""
    with database() as db:
        return [dict(row) for row in db.execute(QUERY, CUTOFF)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--explain", action="store_true", help="show the SQLite query plan")
    args = parser.parse_args()
    with database() as db:
        if args.explain:
            for step in db.execute("EXPLAIN QUERY PLAN " + QUERY, CUTOFF):
                print(step["detail"])
            return

        rows = db.execute(QUERY, CUTOFF)
        writer = csv.writer(sys.stdout)
        writer.writerow(column[0] for column in rows.description)
        writer.writerows(rows)


if __name__ == "__main__":
    main()
