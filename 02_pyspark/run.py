"""Build the synthetic research extract and its separate reporting table."""

import csv
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from pyspark.sql import DataFrame, SparkSession, functions as F

from synthetic import sources

HERE = Path(__file__).resolve().parent
CUTOFF = date(2025, 7, 30)
EPISODE_SCHEMA = [
    ("person_id", "string"),
    ("episode_id", "string"),
    ("discharge_month", "string"),
    ("specialty", "string"),
    ("stay_days", "int"),
    ("next_admission_day", "int"),
    ("first_visit_day", "int"),
]
REPORT_COLUMNS = ["discharge_month", "specialty", "eligible", "followed_up"]


def local_session() -> SparkSession:
    return (
        SparkSession.builder.appName("follow-up")
        .master("local[2]")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "4")
        .getOrCreate()
    )


def extract(stays: DataFrame, visits: DataFrame, observed_through: date) -> DataFrame:
    """One row per eligible home discharge, including those without a visit."""
    spark = stays.sparkSession
    stays = stays.dropDuplicates()
    if stays.where(
        "person_id IS NULL OR episode_id IS NULL OR specialty IS NULL "
        "OR destination IS NULL OR destination NOT IN ('home', 'transfer') "
        "OR admitted_on IS NULL OR discharged_on IS NULL "
        "OR discharged_on < admitted_on"
    ).take(1):
        raise ValueError("Missing or invalid stay fields")
    if stays.groupBy("episode_id").count().where("count > 1").take(1):
        raise ValueError("Conflicting records for the same episode_id")
    if visits.where(
        "person_id IS NULL OR specialty IS NULL OR visited_on IS NULL "
        "OR status IS NULL OR status NOT IN ('completed', 'cancelled')"
    ).take(1):
        raise ValueError("Missing or invalid visit fields")

    stays.createOrReplaceTempView("stays")
    visits.createOrReplaceTempView("visits")
    return spark.sql(
        (HERE / "episodes.sql").read_text(encoding="utf-8"),
        args={"observed_through": observed_through},
    )


def summarize(episodes: DataFrame) -> DataFrame:
    return (
        episodes.groupBy("discharge_month", "specialty")
        .agg(F.count("*").alias("eligible"), F.count("first_visit_day").alias("followed_up"))
        .orderBy("discharge_month", "specialty")
    )


def write_episodes(episodes: DataFrame, destination: Path) -> None:
    """Reject schema drift and unexpected source annotations before replacing Parquet."""
    if episodes.dtypes != EPISODE_SCHEMA:
        raise ValueError("Unexpected episode columns or types")
    # Spark can persist field metadata even if the visible values are unchanged.
    if any(field.metadata for field in episodes.schema):
        raise ValueError("Unexpected field metadata in episode extract")
    episodes.write.mode("overwrite").parquet(str(destination))


def write_report(summary: DataFrame, path: Path) -> None:
    """Keep row-level fields out of the CSV and preserve the last successful run."""
    if summary.columns != REPORT_COLUMNS:
        raise ValueError("Expected only the four reporting columns")
    path.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=path.parent) as tmp:
        staged = Path(tmp) / path.name
        with staged.open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow(REPORT_COLUMNS)
            writer.writerows(summary.toLocalIterator())
        staged.replace(path)


def main() -> None:
    spark = local_session()
    try:
        stays, visits = sources(spark)
        episodes = extract(stays, visits, CUTOFF)
        destination = HERE / "output" / "episodes"
        write_episodes(episodes, destination)
        stored = spark.read.parquet(str(destination))
        stored.agg(
            F.countDistinct("person_id").alias("people"),
            F.count("*").alias("discharges"),
            F.count("first_visit_day").alias("with_visit"),
        ).show()
        write_report(summarize(stored), HERE / "report" / "follow_up.csv")
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
