"""Refresh a monthly series and forecast the next year from its stored snapshot."""

import argparse
from contextlib import closing
import csv
from hashlib import sha256
from io import StringIO
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory

from azure.core.exceptions import AzureError

from forecast import MIN_HISTORY, forecast, local_session
from monthly import STATFIN, fetch_births, load, read_csv
from publish import put_verified, storage, validate_location
from report import write_report


def refresh(args, spark, *, through=None):
    """Use one series key for full refreshes, corrections and incremental updates."""
    if args.statfin:
        name, source, rows = "statfin-12dl", STATFIN, fetch_births()
        title = "Monthly live births in Finland"
    else:
        name, source, rows = args.series, "CSV", read_csv(args.input)
        title = name.replace("-", " ").replace("_", " ").capitalize()

    args.work_dir.mkdir(exist_ok=True, parents=True)
    with closing(sqlite3.connect(args.work_dir / "series.sqlite")) as db:
        history, changed = load(db, name, source, rows, min_months=MIN_HISTORY)
    print(f"{name}: {len(history)} months, {changed} inserted or updated")
    if through is not None:
        months = [month for month, _ in history]
        if through not in months or months.index(through) + 1 < MIN_HISTORY or through == months[-1]:
            raise ValueError("Choose a recorded month with at least 48 months of history and later observations")
        # Backtests use the current release, which can include retrospective corrections.
        history = history[:months.index(through) + 1]
        title += " (backtest)"

    output = StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["month", "value"])
    writer.writerows(history)
    payload = output.getvalue().encode("utf-8")
    # A model revision must never overwrite forecasts made from the same history.
    version = "mllib-v1-" + sha256(payload).hexdigest()[:16]
    if through is not None:
        version = f"backtest-{through}-{version}"
    prefix = f"monthly/{name}/{version}"
    result = args.work_dir / name / version
    with storage(args.account, args.container) as client:
        status, stored = put_verified(client, f"{prefix}/history.csv", payload, "text/csv")
        print(f"{status} and verified {prefix}/history.csv")
        with TemporaryDirectory(dir=args.work_dir) as tmp:
            snapshot = Path(tmp) / "history.csv"
            snapshot.write_bytes(stored)
            observed = read_csv(snapshot)
            fit = forecast(spark, observed)
            print(f"Selected {fit.selected} by validation MAE. Final year MAE: "
                  f"{fit.holdout[fit.selected]:.4g}")
            write_report(Path(tmp), title, observed, fit)
            for filename in ("metrics.csv", "forecast.csv"):
                status, _ = put_verified(client, f"{prefix}/{filename}", (Path(tmp) / filename).read_bytes())
                print(f"{status} and verified {prefix}/{filename}")
            result.mkdir(parents=True, exist_ok=True)
            for path in Path(tmp).iterdir():
                path.replace(result / path.name)
    print(f"Forecast and chart: {result.resolve()}")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--statfin", action="store_true", help="Download monthly births from Statistics Finland")
    source.add_argument("--input", type=Path, help="Local CSV with month,value columns")
    parser.add_argument("--series", help="Stable series name for CSV imports")
    parser.add_argument("--work-dir", required=True, type=Path, help="Database and forecast directory")
    parser.add_argument("--account", help="Azure storage account, omit for local Azurite")
    parser.add_argument("--container", help="Existing private Azure container")
    parser.add_argument("--through", metavar="YYYY-MM", help="Backtest using only history through this month")
    args = parser.parse_args()
    if args.statfin and args.series is not None:
        parser.error("--statfin supplies its own series name")
    if args.input and (not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,62}", args.series or "")
                       or args.series == "statfin-12dl"):
        parser.error("Choose a --series of up to 63 lowercase letters, digits, hyphens or underscores")
    validate_location(args.account, args.container)
    with local_session() as spark:
        refresh(args, spark, through=args.through)


if __name__ == "__main__":
    try:
        main()
    except (OSError, sqlite3.Error, csv.Error, ValueError, AzureError) as error:
        raise SystemExit(str(error)) from error
