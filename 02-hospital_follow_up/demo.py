"""Reproduce the published counts using only PhysioNet's two public v2.2 demos."""

import csv
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from pyspark.sql import SparkSession

from chart import plot_returns
from run import episodes, summarize
from sqlite.run import episodes as sqlite_episodes


SOURCES = {
    "admissions": (
        "https://physionet.org/files/mimic-iv-demo/2.2/hosp/admissions.csv.gz",
        "910b9f160ffdf1e08ea673585393f347c773ccc87d66875c627584a903ae8493",
    ),
    "edstays": (
        "https://physionet.org/files/mimic-iv-ed-demo/2.2/ed/edstays.csv.gz",
        "fc185cb111a70e9dfd8457c6e1da4f9366dee729e072282995dcd7045a5a3c52",
    ),
}


def download(directory: Path) -> None:
    for name, (url, digest) in SOURCES.items():
        with urlopen(url, timeout=60) as response:
            payload = response.read()
        if sha256(payload).hexdigest() != digest:
            raise ValueError(f"Unexpected checksum for {name}.csv.gz")
        (directory / f"{name}.csv.gz").write_bytes(payload)


def reproduce(spark: SparkSession, directory: Path, output: Path) -> None:
    for name in SOURCES:
        frame = spark.read.csv(str(directory / f"{name}.csv.gz"), header=True, mode="FAILFAST", escape='"')
        frame.createOrReplaceTempView(name)

    rows = episodes(spark, "admissions", "edstays")
    # Only this small, checksum-pinned public example runs the independent row check.
    expected = list(sqlite_episodes(directory))
    actual = [row.asDict() for row in rows.orderBy("hadm_id").collect()]
    if actual != expected or not actual:
        raise ValueError("Spark and SQLite must agree on every discharge in the public example")

    counts = summarize(rows)
    output.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=output) as temp:
        path = Path(temp) / "returns.csv"
        with path.open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow(counts.columns)
            writer.writerows(counts.collect())
        chart = path.with_suffix(".png")
        plot_returns(path, chart)
        path.replace(output / path.name)
        chart.replace(output / chart.name)
    print(f"Spark and SQLite agree on {len(actual)} discharges. Counts and chart in {output}")


if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        directory = Path(temp)
        download(directory)
        builder = (SparkSession.builder.master("local[2]").appName("MIMIC-IV public demo")
                   .config("spark.ui.enabled", "false").config("spark.sql.shuffle.partitions", "4"))
        with builder.getOrCreate() as session:
            reproduce(session, directory, Path(__file__).resolve().parent / "report")
