"""Run notebook transformations locally with Spark temporary views in place of Unity Catalog."""

import json
import os
from pathlib import Path
import tempfile
import unittest

from pyspark.sql import SparkSession

HERE = Path(__file__).resolve().parent


def cells(name):
    notebook = json.loads((HERE / "pipeline" / name).read_text())
    return ["".join(c["source"]) for c in notebook["cells"] if c["cell_type"] == "code"]


def local_sql(spark, sql):
    # Local Spark has no Unity Catalog. Keep the actual SELECTs and assertions.
    for schema in ("bronze", "silver", "gold"):
        sql = sql.replace(f"workouts_demo.{schema}.", "")
    sql = sql.replace("CREATE OR REPLACE TABLE", "CREATE OR REPLACE TEMP VIEW")
    sql = sql.replace("CREATE OR REPLACE VIEW", "CREATE OR REPLACE TEMP VIEW")
    for statement in sql.split(";"):
        if statement.strip() and not statement.strip().startswith("USE "):
            spark.sql(statement).collect()


def pipeline(spark, csv):
    # Run the notebook's CSV reader and header checks on a local file.
    bronze, = cells("01_bronze_load_py.ipynb")
    reader = bronze[bronze.index("# A Strava description"):bronze.index("# Write to bronze table")]
    scope = {"spark": spark, "landing_csv": str(csv), "re": __import__("re")}
    exec(reader, scope)
    scope["df"].createOrReplaceTempView("activities_raw")
    for notebook in ("02_silver_sql.ipynb", "03_gold_sql.ipynb"):
        for sql in cells(notebook):
            local_sql(spark, sql)
    local_sql(spark, (HERE / "pipeline/04_training.sql").read_text())


class PipelineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
        cls.spark = (SparkSession.builder.master("local[2]").appName("training-test")
                     .config("spark.ui.enabled", "false")
                     .config("spark.sql.shuffle.partitions", "2").getOrCreate())
        cls.addClassCleanup(cls.spark.stop)

    def test_dashboard(self):
        pipeline(self.spark, HERE / "sample/activities.csv")
        self.assertEqual(self.spark.table("activities").count(), 5)
        runs = self.spark.table("summary_by_sport").where("sport = 'Run'").first()
        self.assertEqual((runs.activities, runs.avg_speed_kmh), (2, 11.0))
        dashboard = json.loads((HERE / "dashboard.lvdash.json").read_text())
        for dataset in dashboard["datasets"]:
            query = "".join(dataset["queryLines"]).replace("workouts_demo.gold.", "")
            self.assertTrue(self.spark.sql(query).take(1))

    def test_full_weeks_and_short_history(self):
        # 28 April is a Monday. The baseline starts 6 January, recent starts 31 March.
        header = (HERE / "sample/activities.csv").read_text().splitlines()[0]
        rows = [
            '1,"6 Jan 2025, 09:00:00",Run,3600,3600,5000,10',
            '2,"30 Mar 2025, 09:00:00",Run,3600,3600,5000,10',
            '3,"31 Mar 2025, 09:00:00",Run,3600,3600,5000,10',
            '3,"31 Mar 2025, 09:00:00",Run,3600,3600,5000,10',
            '4,"27 Apr 2025, 09:00:00",Ride,7200,7200,35000,30',
            '5,"28 Apr 2025, 09:00:00",Run,3600,3600,5000,10',
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "activities.csv"
            for full in (True, False):
                path.write_text("\n".join([header] + (rows if full else rows[1:])) + "\n")
                pipeline(self.spark, path)
                result = {r.sport: r for r in self.spark.table("weekly_training").collect()}
                run = result["Run"]
                self.assertEqual(str(run.through_sunday), "2025-04-27")
                self.assertEqual(run.weekly_hours_last_4, 0.25)
                self.assertEqual(run.weekly_hours_prior_12, 0.17 if full else None)
                self.assertEqual(run.change_pct, 50.0 if full else None)
                self.assertEqual(result["Ride"].weekly_hours_last_4, 0.5)
                self.assertIsNone(result["Ride"].change_pct)


if __name__ == "__main__":
    unittest.main()
