"""Compare emergency visits and readmissions using two MIMIC-IV tables in Spark."""

import argparse
from pathlib import Path

from pyspark import SparkFiles
from pyspark.sql import DataFrame, SparkSession, functions as F


def check_keys(admissions: DataFrame, edstays: DataFrame) -> None:
    """Fail before counting if a join could duplicate stays or cross patients."""
    for frame, key, invalid in (
        (admissions, "hadm_id", """
            admittime IS NULL OR dischtime IS NULL OR admittime > dischtime
            OR hospital_expire_flag IS NULL OR hospital_expire_flag NOT IN ('0', '1')
        """),
        (edstays, "stay_id", "intime IS NULL OR trim(hadm_id) = ''"),
    ):
        missing = f"subject_id IS NULL OR trim(subject_id) = '' OR {key} IS NULL OR trim({key}) = ''"
        if not frame.where(f"({missing}) OR ({invalid})").isEmpty():
            raise ValueError(f"Missing or invalid fields in the table keyed by {key}")
        if not frame.groupBy(key).count().where("count > 1").isEmpty():
            raise ValueError(f"Duplicate {key}")

    # An emergency visit can end without a hospital admission.
    linked = edstays.where("hadm_id IS NOT NULL")
    if not linked.join(admissions, ["subject_id", "hadm_id"], "left_anti").isEmpty():
        raise ValueError("An ED visit references an unknown admission for this patient")


def episodes(spark: SparkSession, admissions: str, edstays: str) -> DataFrame:
    """Match returns inside Spark. Keep identifiers here for discharge-level checks."""
    # The source records wall-clock times without time zones. Use fixed 24-hour days.
    spark.conf.set("spark.sql.session.timeZone", "UTC")
    stays = spark.table(admissions).selectExpr(
        "cast(subject_id AS STRING) AS subject_id", "cast(hadm_id AS STRING) AS hadm_id",
        "try_cast(admittime AS TIMESTAMP) AS admittime",
        "try_cast(dischtime AS TIMESTAMP) AS dischtime",
        "discharge_location", "cast(hospital_expire_flag AS STRING) AS hospital_expire_flag",
    )
    visits = spark.table(edstays).selectExpr(
        "cast(subject_id AS STRING) AS subject_id", "cast(hadm_id AS STRING) AS hadm_id",
        "cast(stay_id AS STRING) AS stay_id", "try_cast(intime AS TIMESTAMP) AS intime",
    )
    check_keys(stays, visits)
    query = Path(__file__).with_name("episodes.sql")
    if not query.exists():  # Distributed to a remote driver with spark-submit --files
        query = Path(SparkFiles.get("episodes.sql"))
    return spark.sql(query.read_text(encoding="utf-8"), admissions=stays, edstays=visits)


def summarize(rows: DataFrame) -> DataFrame:
    """One mutually exclusive outcome per discharge, with no patient identifiers."""
    ed = F.col("ed_stay_id").isNotNull()
    readmitted = F.col("hours_to_readmission").isNotNull()
    return rows.groupBy("discharge_location").agg(
        F.count("*").alias("discharges"),
        F.count_if(ed & ~readmitted).alias("ed_only"),
        F.count_if(~ed & readmitted).alias("admission_only"),
        F.count_if(ed & readmitted).alias("both"),
        F.count_if(~ed & ~readmitted).alias("neither"),
    ).orderBy("discharge_location")


def publish(spark: SparkSession, admissions: str, edstays: str, output: str) -> None:
    """Create a new summary in the configured catalog, preserving earlier runs."""
    counts = summarize(episodes(spark, admissions, edstays))
    counts.write.mode("errorifexists").saveAsTable(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--admissions", required=True, help="Spark table for MIMIC-IV hosp.admissions")
    parser.add_argument("--edstays", required=True, help="Spark table for MIMIC-IV ed.edstays")
    parser.add_argument("--output", required=True, help="New table for counts by discharge location")
    args = parser.parse_args()
    with SparkSession.builder.appName("Hospital returns").getOrCreate() as session:
        publish(session, args.admissions, args.edstays, args.output)
