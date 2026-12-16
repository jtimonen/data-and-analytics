"""Run notebook transformations locally with Spark temporary views in place of Unity Catalog."""

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import matplotlib
from pyspark.sql import SparkSession

import deliver

HERE = Path(__file__).resolve().parent


def cells(name):
    notebook = json.loads((HERE / "pipeline" / name).read_text())
    return ["".join(c["source"]) for c in notebook["cells"] if c["cell_type"] == "code"]


def without_catalog(sql):
    for schema in ("bronze", "silver", "gold"):
        sql = sql.replace(f"workouts_demo.{schema}.", "")
    return sql


def local_sql(spark, sql):
    # Local Spark has no Unity Catalog. Keep the actual SELECTs and assertions.
    sql = without_catalog(sql).replace("CREATE OR REPLACE TABLE", "CREATE OR REPLACE TEMP VIEW")
    sql = sql.replace("CREATE OR REPLACE VIEW", "CREATE OR REPLACE TEMP VIEW")
    for statement in sql.split(";"):
        if statement.strip() and not statement.strip().startswith("USE "):
            spark.sql(statement).collect()


def readers():
    definitions, _ = cells("01_bronze_load_py.ipynb")
    scope = {}
    exec(definitions, scope)
    return scope["read_batch"], scope["pending_files"]


def pipeline(spark, *paths):
    read_batch, _ = readers()
    raw = read_batch(spark, str(paths[0]))
    for path in paths[1:]:
        raw = raw.unionByName(read_batch(spark, str(path)))
    raw.createOrReplaceTempView("activities_raw")
    for notebook in ("02_silver_sql.ipynb", "03_gold_sql.ipynb"):
        for sql in cells(notebook):
            local_sql(spark, sql)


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
        self.assertAlmostEqual(runs.avg_elevation_per_distance, (50/5000 + 80/12000) / 2, places=6)
        dashboard = json.loads((HERE / "dashboard.lvdash.json").read_text())
        datasets = {}
        for dataset in dashboard["datasets"]:
            query = without_catalog("".join(dataset["queryLines"]))
            datasets[dataset["name"]] = self.spark.sql(query)
        charts = []
        for page in dashboard["pages"]:
            for tile in page["layout"]:
                widget = tile["widget"]
                self.assertTrue(widget["queries"])
                for request in widget["queries"]:
                    query = request["query"]
                    source = datasets[query["datasetName"]]
                    fields = {f["name"]: f["expression"] for f in query["fields"]}
                    # Execute the dashboard's own projections and aggregate expressions.
                    sql = "SELECT " + ", ".join(fields.values()) + " FROM {dataset}"
                    if not query["disaggregated"]:
                        sql += " GROUP BY ALL"
                    self.assertTrue(self.spark.sql(sql, dataset=source).take(1))
                    for encoding in widget["spec"]["encodings"].values():
                        self.assertIn(encoding["fieldName"], fields)
                    charts.append(widget["spec"]["widgetType"])
        self.assertCountEqual(charts, ["bar", "bar", "heatmap"])

    def test_exploration(self):
        samples = [HERE / "sample/activities.csv", HERE / "sample/activities.json"]
        pipeline(self.spark, *samples)
        dbutils = Mock()
        dbutils.fs.ls.return_value = samples

        def display(item):
            if item is not samples:
                item.take(1)  # Materialise each Spark query as the notebook display would.

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        self.addCleanup(plt.close, "all")
        scope = {"spark": self.spark, "dbutils": dbutils, "display": display}
        notebook = json.loads((HERE / "exploration.ipynb").read_text())
        with patch.object(plt, "show", side_effect=lambda: plt.gcf().canvas.draw()) as show:
            for cell in notebook["cells"]:
                if cell["cell_type"] == "code":
                    exec(without_catalog("".join(cell["source"])), scope)
        dbutils.fs.ls.assert_called_once_with("/Volumes/workouts_demo/bronze/landing/")
        self.assertEqual(len(scope["recent"]), 6)
        self.assertEqual({row.activity_id for row in scope["repeated"].collect()}, {101})
        exclusions = {row.activity_id: row.issue for row in scope["excluded"].collect()}
        self.assertEqual(exclusions[106], "missing or unsupported sport")
        self.assertEqual(exclusions[109], "invalid duration")
        self.assertEqual(scope["counts"]["Run", 2], 2)
        self.assertEqual(show.call_count, 5)

    def test_new_delivery(self):
        # Capture the files at the CLI boundary so Spark reads exactly what deliver.py would send.
        landing = Path(self.enterContext(tempfile.TemporaryDirectory()))

        def copy_to_landing(command, *, check):
            self.assertTrue(check)
            self.assertEqual(command[:3], ["databricks", "fs", "cp"])
            source = Path(command[3])
            self.assertEqual(command[4:], [f"{deliver.VOLUME}/{source.name}", "--profile", "workouts"])
            (landing / source.name).write_bytes(source.read_bytes())

        for name in ("activities.csv", "activities.json"):
            args = ["deliver.py", "--profile", "workouts", "--file", str(HERE / "sample" / name)]
            with patch("sys.argv", args), patch("deliver.subprocess.run", copy_to_landing):
                deliver.main()

        csv, = landing.glob("*.csv")
        response, = landing.glob("*.json")
        _, pending = readers()
        self.assertEqual(pending([csv, response], {csv.name}), [response])
        self.assertEqual(pending([csv, response], {csv.name, response.name}), [])
        pipeline(self.spark, csv, response)
        raw = self.spark.table("activities_raw")
        self.assertEqual(raw.count(), 11)
        self.assertEqual(raw.where("activity_id = '101'").count(), 3)
        # A second source repeats a run, adds a ride and contains an invalid walk.
        self.assertEqual(self.spark.table("activities").count(), 6)
        self.assertEqual(self.spark.table("activities").where("activity_id = 101").count(), 1)
        rejected = self.spark.table("activity_checks").where("activity_id = 109").first()
        self.assertEqual((rejected.source_file, rejected.issue), (response.name, "invalid duration"))
        rides = self.spark.table("summary_by_sport").where("sport = 'Ride'").first()
        self.assertEqual(rides.activities, 2)

    def test_conflict_prevents_publication(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "overlap.json"
            record = json.loads((HERE / "sample/activities.json").read_text())[0]
            record["distance"] += 500
            path.write_text(json.dumps([record]))
            with self.assertRaisesRegex(Exception, "Conflicting measurements"):
                pipeline(self.spark, HERE / "sample/activities.csv", path)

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
            # Rows excluded from Silver must not extend the observation period.
            '6,"1 Jan 2025, 09:00:00",Swim,3600,3600,5000,10',
            '7,"5 May 2025, 09:00:00",Swim,3600,3600,5000,10',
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
