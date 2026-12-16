"""Export one row per eligible discharge from a SQLite database."""

import argparse
import csv
from contextlib import closing, contextmanager
from datetime import date
from pathlib import Path
import sqlite3
import sys

HERE = Path(__file__).resolve().parent
QUERY = (HERE / "follow_up.sql").read_text(encoding="utf-8")
CUTOFF = {"observed_through": "2025-07-30"}


@contextmanager
def database(path=":memory:"):
    """Build the small synthetic database for local runs and regression tests."""
    with closing(sqlite3.connect(path)) as db:
        db.row_factory = sqlite3.Row
        for script in ("schema.sql", "sample.sql"):
            db.executescript((HERE / script).read_text(encoding="utf-8"))
        yield db


def episodes():
    """Return one record per eligible home discharge for comparison with Spark."""
    with database() as db:
        return [dict(row) for row in db.execute(QUERY, CUTOFF)]


def read_only(path):
    return closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, help="existing SQLite file matching schema.sql")
    parser.add_argument("--observed-through", type=date.fromisoformat, help="last date covered (YYYY-MM-DD)")
    parser.add_argument("--explain", action="store_true", help="show the SQLite query plan")
    args = parser.parse_args()
    if args.database and not args.observed_through:
        parser.error("--database requires --observed-through")
    cutoff = {"observed_through": args.observed_through.isoformat()} if args.observed_through else CUTOFF
    with read_only(args.database) if args.database else database() as db:
        if args.explain:
            for step in db.execute("EXPLAIN QUERY PLAN " + QUERY, cutoff):
                print(step[3])
            return

        rows = db.execute(QUERY, cutoff)
        writer = csv.writer(sys.stdout)
        writer.writerow(column[0] for column in rows.description)
        writer.writerows(rows)


if __name__ == "__main__":
    main()
