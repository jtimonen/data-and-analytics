"""Link stays and visits from CSV files, or run the built-in synthetic dataset."""

import argparse
import csv
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from pyspark.sql import DataFrame, SparkSession, functions as F

HERE = Path(__file__).resolve().parent
CUTOFF = date(2025, 7, 30)
STAY_COLUMNS = ["person_id", "episode_id", "specialty", "admitted_on", "discharged_on", "destination"]
VISIT_COLUMNS = ["person_id", "specialty", "visited_on", "status"]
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


def read_sources(spark: SparkSession, input_dir: str | Path) -> tuple[DataFrame, DataFrame]:
    """Read the same pair of CSVs on local Spark or a Databricks volume."""
    def read(name: str, columns: list[str]) -> DataFrame:
        # Keep identifiers as strings, including leading zeroes. A failed date
        # conversion becomes null and fails the required-field checks in extract.
        frame = spark.read.csv(
            f"{str(input_dir).rstrip('/')}/{name}.csv",
            header=True, inferSchema=False, mode="FAILFAST", escape='"',
            unescapedQuoteHandling="RAISE_ERROR",
        )
        if frame.columns != columns:
            raise ValueError(f"{name}.csv must have this header: {','.join(columns)}")
        for field in columns:
            if field.endswith("_on"):
                frame = frame.withColumn(field, F.when(
                    F.col(field).rlike(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"),
                    F.expr(f"try_cast({field} AS DATE)"),
                ))
        return frame

    return read("stays", STAY_COLUMNS), read("visits", VISIT_COLUMNS)


def extract(stays: DataFrame, visits: DataFrame, observed_through: date) -> DataFrame:
    """One row per eligible home discharge, including those without a visit."""
    spark = stays.sparkSession
    stays = stays.dropDuplicates()
    if stays.where(
        "person_id IS NULL OR episode_id IS NULL OR specialty IS NULL "
        "OR trim(person_id) = '' OR trim(episode_id) = '' OR trim(specialty) = '' "
        "OR destination IS NULL OR destination NOT IN ('home', 'transfer') "
        "OR admitted_on IS NULL OR discharged_on IS NULL "
        "OR discharged_on < admitted_on"
    ).take(1):
        raise ValueError("Missing or invalid stay fields")
    if stays.groupBy("episode_id").count().where("count > 1").take(1):
        raise ValueError("Conflicting records for the same episode_id")
    if visits.where(
        "person_id IS NULL OR specialty IS NULL OR visited_on IS NULL "
        "OR trim(person_id) = '' OR trim(specialty) = '' "
        "OR status IS NULL OR status NOT IN ('completed', 'cancelled')"
    ).take(1):
        raise ValueError("Missing or invalid visit fields")

    # Bind DataFrames to this query without replacing views in the caller's session.
    return spark.sql(
        (HERE / "episodes.sql").read_text(encoding="utf-8"),
        args={"observed_through": observed_through},
        stays=stays,
        visits=visits,
    )


def summarize(episodes: DataFrame) -> DataFrame:
    return (
        episodes.groupBy("discharge_month", "specialty")
        .agg(F.count("*").alias("eligible"), F.count("first_visit_day").alias("followed_up"))
        .orderBy("discharge_month", "specialty")
    )


def monthly_rates(counts: DataFrame) -> DataFrame:
    """Compare observed follow-up with the first month's specialty mix."""
    return counts.sparkSession.sql((HERE / "trend.sql").read_text(encoding="utf-8"), counts=counts)


def write_episodes(episodes: DataFrame, destination: Path, *, overwrite: bool = False) -> None:
    """Reject schema drift and unexpected source annotations before writing Parquet."""
    if episodes.dtypes != EPISODE_SCHEMA:
        raise ValueError("Unexpected episode columns or types")
    # Spark can persist field metadata even if the visible values are unchanged.
    if any(field.metadata for field in episodes.schema):
        raise ValueError("Unexpected field metadata in episode extract")
    episodes.write.mode("overwrite" if overwrite else "errorifexists").parquet(str(destination))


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


def run(spark: SparkSession, input_dir: Path | None, observed_through: date,
        output_dir: Path | None) -> None:
    """Keep local exports from external data separate from the bundled example."""
    if input_dir is None and output_dir is None:
        from synthetic import sources

        stays, visits = sources(spark)
        destination = HERE / "output" / "episodes"
        report = HERE / "report" / "follow_up.csv"
    else:
        if input_dir is None or output_dir is None:
            raise ValueError("Supply both input and output directories")
        if output_dir.exists():
            raise FileExistsError(f"Choose a new output directory: {output_dir}")
        stays, visits = read_sources(spark, input_dir)
        destination = output_dir / "episodes"
        report = output_dir / "follow_up.csv"

    episodes = extract(stays, visits, observed_through)
    if output_dir is not None:
        output_dir.mkdir(parents=True, mode=0o700, exist_ok=False)
    write_episodes(episodes, destination, overwrite=output_dir is None)
    stored = spark.read.parquet(str(destination))
    stored.agg(
        F.countDistinct("person_id").alias("people"),
        F.count("*").alias("discharges"),
        F.count("first_visit_day").alias("with_visit"),
    ).show()
    counts = summarize(stored)
    write_report(counts, report)
    monthly_rates(counts).show()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, help="directory with stays.csv and visits.csv")
    parser.add_argument("--observed-through", type=date.fromisoformat, help="coverage end (YYYY-MM-DD)")
    parser.add_argument("--output-dir", type=Path, help="new directory for Parquet and CSV outputs")
    args = parser.parse_args()
    if any(vars(args).values()) and not all(vars(args).values()):
        parser.error("Supply --input-dir, --observed-through and --output-dir together")
    if args.output_dir and args.output_dir.exists():
        parser.error("Choose a new --output-dir")
    spark = local_session()
    try:
        run(spark, args.input_dir, args.observed_through or CUTOFF, args.output_dir)
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
