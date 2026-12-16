"""Load a monthly series into SQLite, then export its complete history as CSV."""

import argparse
import csv
from contextlib import closing
from datetime import date
import json
import math
from pathlib import Path
import re
import sqlite3
import sys
from urllib.request import Request, urlopen

STATFIN = "https://pxdata.stat.fi/PxWeb/api/v1/en/StatFin/synt/12dl.px"
YEAR, MONTH, BIRTHS = "timeperiod_y", "kuukausi_1_20060101", "synt-vm01"


def parse_births(response):
    """Check all twelve months against each published annual total."""
    if [column["code"] for column in response["columns"]] != [YEAR, MONTH, BIRTHS]:
        raise ValueError("Unexpected Statistics Finland dimensions")
    totals, records = {}, {}
    for row in response["data"]:
        year, code = row["key"]
        raw, = row["values"]
        if not isinstance(raw, str) or not raw.isdigit() or not re.fullmatch(r"[0-9]{4}", year):
            raise ValueError("Invalid or unavailable observation")
        if code == "SSS" and year not in totals:
            totals[year] = int(raw)
        elif re.fullmatch(r"M(0[1-9]|1[0-2])", code) and (year, code) not in records:
            records[year, code] = int(raw)
        else:
            raise ValueError(f"Unknown or duplicate observation for {year} {code}")
    if not totals or len(records) != 12 * len(totals):
        raise ValueError("Missing months or annual totals")
    for year, total in totals.items():
        months = [records.get((year, f"M{n:02}")) for n in range(1, 13)]
        if None in months or sum(months) != total:
            raise ValueError(f"Monthly counts do not match the published total for {year}")
    return [(f"{year}-{code[1:]}", value) for (year, code), value in records.items()]


def fetch_births():
    selection = {"filter": "all", "values": ["*"]}
    query = [{"code": key, "selection": selection} for key in (YEAR, MONTH)]
    query.append({"code": "contentscode", "selection": {"filter": "item", "values": [BIRTHS]}})
    body = json.dumps({"query": query, "response": {"format": "json"}}).encode()
    request = Request(STATFIN, data=body, headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=30) as response:
        return parse_births(json.load(response))


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file, strict=True)
        if next(reader, None) != ["month", "value"]:
            raise ValueError("CSV header must be month,value")
        return [(month, float(value)) for month, value in reader]


def load(db, name, source, rows, *, min_months=1):
    """Apply new and corrected months atomically. Reject gaps in the resulting series."""
    if not rows or len({month for month, _ in rows}) != len(rows):
        raise ValueError("Expected a nonempty series with unique months")
    for month, value in rows:
        if not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", month) or not math.isfinite(value):
            raise ValueError("Expected YYYY-MM and a finite number")
    db.executescript(Path(__file__).with_suffix(".sql").read_text(encoding="utf-8"))
    with db:
        db.execute("INSERT OR IGNORE INTO series VALUES (?, ?)", (name, source))
        if db.execute("SELECT source FROM series WHERE name=?", (name,)).fetchone()[0] != source:
            raise ValueError("Use a different series name for this source")
        changed = db.executemany("""
            INSERT INTO observations(series, month, value) VALUES (?, ?, ?)
            ON CONFLICT(series, month) DO UPDATE SET
                value=excluded.value, changed_at=CURRENT_TIMESTAMP
            WHERE observations.value <> excluded.value
        """, [(name, month, value) for month, value in rows]).rowcount
        history = db.execute(
            "SELECT month, value FROM observations WHERE series=? ORDER BY month", (name,)
        ).fetchall()
        if len(history) < min_months:
            raise ValueError(f"Need at least {min_months} months of observations")
        first, last = (date.fromisoformat(row[0] + "-01") for row in (history[0], history[-1]))
        if (last.year - first.year) * 12 + last.month - first.month + 1 != len(history):
            raise ValueError("Missing months in the combined history")
    return history, changed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--statfin", action="store_true", help="Download Finnish monthly live births")
    inputs.add_argument("--input", type=Path, help="CSV with month,value columns")
    parser.add_argument("--series", help="Stable series name for your CSV")
    args = parser.parse_args()
    if (args.input and not args.series) or (args.statfin and args.series):
        parser.error("Use --input and --series together, or --statfin")
    source = STATFIN if args.statfin else "CSV"
    name = "statfin-12dl" if args.statfin else args.series
    records = fetch_births() if args.statfin else read_csv(args.input)
    args.database.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(args.database)) as db:
        history, changed = load(db, name, source, records)
    print(f"{name}: {len(history)} months, {changed} inserted or updated", file=sys.stderr)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["month", "value"])
    writer.writerows(history)


if __name__ == "__main__":
    try:
        main()
    except (OSError, sqlite3.Error, csv.Error, ValueError, KeyError) as error:
        raise SystemExit(str(error)) from error
