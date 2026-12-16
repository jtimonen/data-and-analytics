"""Deliver workout exports or recent activity summaries to a Unity Catalog volume."""

import argparse
import csv
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

VOLUME = "dbfs:/Volumes/workouts_demo/bronze/landing"
CSV_FIELDS = ("Activity ID", "Activity Date", "Activity Type", "Elapsed Time5",
              "Moving Time", "Distance17", "Elevation Gain")
JSON_FIELDS = ("id", "start_date", "type", "elapsed_time", "moving_time",
               "distance", "total_elevation_gain")


def csv_summary(path):
    """Send only the seven measurements. Leave notes, routes and other columns local."""
    output = StringIO()
    writer = csv.writer(output, lineterminator="\n")
    with path.open(encoding="utf-8-sig", newline="") as src:
        reader = csv.reader(src, strict=True)
        header = [field.strip() for field in next(reader, [])]
        # Match Spark's zero-based suffixes for duplicate names in a full export.
        names = [f"{name}{i}" if header.count(name) > 1 else name
                 for i, name in enumerate(header)]
        if any(names.count(field) != 1 for field in CSV_FIELDS):
            raise ValueError("Check CSV headers and units against sample/activities.csv")
        indexes = [names.index(field) for field in CSV_FIELDS]
        writer.writerow(CSV_FIELDS)
        count = 0
        for row in reader:
            if len(row) != len(header):
                raise ValueError(f"Unexpected column count on line {reader.line_num}")
            writer.writerow([row[i] for i in indexes])
            count += 1
        if not count:
            raise ValueError("No activities in the CSV")
    return output.getvalue().encode()


def recent(days, token):
    """Use a fixed end time so a new workout cannot shift pages mid-request."""
    before = int(time.time())
    after = before - days * 86400
    page = 1
    while True:
        params = urlencode(dict(after=after, before=before, page=page, per_page=100))
        request = Request(f"https://www.strava.com/api/v3/athlete/activities?{params}",
                          headers={"Authorization": f"Bearer {token}"})
        with urlopen(request, timeout=30) as response:
            rows = json.load(response)
        if not isinstance(rows, list):
            raise ValueError("Expected a list of activity summaries")
        if not rows:
            return
        yield from rows
        page += 1


def json_summary(records):
    summaries = []
    for record in records:
        if not isinstance(record, dict) or "id" not in record:
            raise ValueError("Expected JSON activity objects with IDs")
        summary = {field: record.get(field) for field in JSON_FIELDS}
        if any(isinstance(v, (list, dict)) for v in summary.values()):
            raise ValueError("Unexpected nested measurement")
        summaries.append(summary)
    if not summaries:
        return None
    return json.dumps(summaries, allow_nan=False, separators=(",", ":")).encode()


def deliver(payload, suffix, profile):
    # A retry has the same name. Never overwrite a previous delivery.
    name = f"{sha256(payload).hexdigest()}{suffix}"
    with TemporaryDirectory() as directory:
        path = Path(directory) / name
        path.write_bytes(payload)
        subprocess.run(["databricks", "fs", "cp", str(path), f"{VOLUME}/{name}",
                        "--profile", profile], check=True)
    print(f"{VOLUME}/{name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--file", type=Path, help="CSV archive or JSON array of activities")
    source.add_argument("--days", type=int, help="Fetch the last N days using STRAVA_ACCESS_TOKEN")
    parser.add_argument("--profile", required=True, help="Databricks CLI workspace profile")
    args = parser.parse_args()
    if args.days is not None:
        token = os.environ.get("STRAVA_ACCESS_TOKEN")
        if not token or args.days <= 0:
            parser.error("Provide a positive number of days and a valid STRAVA_ACCESS_TOKEN")
        payload = json_summary(recent(args.days, token))
        suffix = ".json"
    else:
        suffix = args.file.suffix.lower()
        if suffix == ".csv":
            payload = csv_summary(args.file)
        elif suffix == ".json":
            payload = json_summary(json.loads(args.file.read_text(encoding="utf-8-sig")))
        else:
            parser.error("Supply a .csv or .json file")
    if payload is None:
        print("No activities to send")
        return
    deliver(payload, suffix, args.profile)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, csv.Error, subprocess.CalledProcessError) as exc:
        raise SystemExit(str(exc)) from exc
