"""Generate fictional hospital stays and outpatient encounters entirely in Spark."""

from pyspark.sql import DataFrame, SparkSession, functions as F


def sources(spark: SparkSession) -> tuple[DataFrame, DataFrame]:
    # Seven months of home discharges. July deliberately lacks 30 days of coverage.
    rows = (
        spark.range(7_000)
        .withColumn("month_index", (F.col("id") / 1_000).cast("int"))
        .withColumn("slot", (F.col("id") % 1_000).cast("int"))
        .withColumn("rank_in_block", F.col("slot") % 100)
    )
    month, slot, rank = F.col("month_index"), F.col("slot"), F.col("rank_in_block")
    # The first 100 people of each month return three months later.
    person = F.when(slot < 100, F.col("id") % 3_000).otherwise(F.col("id"))
    cardiac = slot < 800 - 100 * month
    events = (
        rows.withColumn("person_id", F.format_string("P%04d", person))
        .withColumn("episode_id", F.format_string("E%04d", "id"))
        .withColumn("specialty", F.when(cardiac, "cardiology").otherwise("neurology"))
        .withColumn(
            "discharged_on",
            F.date_add(F.add_months(F.lit("2025-01-01").cast("date"), month), slot % 28),
        )
        .withColumn("admitted_on", F.date_sub("discharged_on", 1 + slot % 8))
        .withColumn("destination", F.lit("home"))
    )
    stay_columns = [
        "person_id", "episode_id", "specialty", "admitted_on", "discharged_on", "destination"
    ]
    stays = events.select(*stay_columns)

    # A subsequent admission ending in a transfer still closes the prior visit window.
    returns = events.where((rank == 99) & (month < 6)).select(
        "person_id",
        F.concat(F.lit("R"), "episode_id").alias("episode_id"),
        "specialty",
        F.date_add("discharged_on", 7).alias("admitted_on"),
        F.date_add("discharged_on", 9).alias("discharged_on"),
        F.lit("transfer").alias("destination"),
    )

    # Within each 100 discharges, both specialties improve by one point per month.
    # The mix shifts towards neurology, which has a lower starting rate.
    attended = rank < F.when(cardiac, 80).otherwise(50) + month
    day = 1 + F.pmod(F.xxhash64("id"), F.lit(30)).cast("int")

    def visit(delay, status):
        return F.struct(
            F.date_add("discharged_on", delay).alias("visited_on"), status.alias("status")
        )

    # Late visits, cancellations, repeat visits and post-readmission visits exercise
    # the extraction rules. The source snapshot ends on 30 July.
    scheduled = visit(F.when(rank == 99, 11).when(attended, day).otherwise(31), F.lit("completed"))
    extra = visit(F.lit(14), F.when(rank < 10, "completed").otherwise("cancelled"))
    visits = (
        events.select("person_id", "specialty", F.explode(F.array(scheduled, extra)).alias("event"))
        .select("person_id", "specialty", "event.*")
        .where(F.col("visited_on") <= "2025-07-30")
    )
    return stays.unionByName(returns), visits
