"""Check 30-day hospital returns using SQLite and the two MIMIC-IV source tables."""

import argparse
from contextlib import closing
import csv
import gzip
from pathlib import Path
import sqlite3

HERE = Path(__file__).resolve().parent
QUERY = (HERE / "returns.sql").read_text(encoding="utf-8")
ADMISSIONS = "subject_id,hadm_id,admittime,dischtime,discharge_location,hospital_expire_flag"
EDSTAYS = "subject_id,hadm_id,stay_id,intime"


def records(folder, table, columns):
    files = [folder / f"{table}{ext}" for ext in (".csv", ".csv.gz")]
    matches = [path for path in files if path.is_file()]
    if len(matches) != 1:
        raise ValueError(f"Supply exactly one {table}.csv or {table}.csv.gz")
    path = matches[0]
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file, strict=True)
        fields = columns.split(",")
        if any((reader.fieldnames or []).count(field) != 1 for field in fields):
            raise ValueError(f"{path.name} requires {columns}")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"Wrong column count in {path.name} at line {reader.line_num}")
            yield tuple(row[name] or None for name in fields)


def load(db, input_dir):
    db.executescript((HERE / "schema.sql").read_text(encoding="utf-8"))
    with db:
        db.executemany(f"INSERT INTO admissions ({ADMISSIONS}) VALUES (?,?,?,?,?,?)",
                       records(input_dir, "admissions", ADMISSIONS))
        db.executemany(f"INSERT INTO edstays ({EDSTAYS}) VALUES (?,?,?,?)",
                       records(input_dir, "edstays", EDSTAYS))


def episodes(input_dir: Path):
    """Yield one row per eligible discharge without persisting the source tables."""
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        load(db, input_dir)
        for row in db.execute(QUERY):
            yield dict(row)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", required=True, type=Path)
    parser.add_argument("--save-db", type=Path, help="retain the tables in a new SQLite file")
    parser.add_argument("--explain", action="store_true", help="print the query plan instead of totals")
    args = parser.parse_args()
    with closing(sqlite3.connect(":memory:")) as db:
        load(db, args.input_dir)
        if args.save_db:
            args.save_db.touch(mode=0o600, exist_ok=False)
            with closing(sqlite3.connect(args.save_db)) as saved:
                db.backup(saved)
        if args.explain:
            for step in db.execute("EXPLAIN QUERY PLAN " + QUERY):
                print(step[3])
        else:
            sql = QUERY.rstrip().removesuffix(";")
            total, ed, admitted, both = db.execute(f"""
                SELECT count(*), count(ed_stay_id), count(hours_to_readmission),
                       count(*) FILTER (WHERE ed_stay_id IS NOT NULL AND hours_to_readmission IS NOT NULL)
                FROM ({sql})
            """).fetchone()
            print(f"{total} discharges, {ed} with an ED visit, {admitted} with a readmission, {both} with both")


if __name__ == "__main__":
    try:
        main()
    except (OSError, sqlite3.Error, csv.Error, ValueError) as error:
        raise SystemExit(str(error)) from error
