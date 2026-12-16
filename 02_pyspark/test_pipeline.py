"""Reconcile the Spark extract with the SQLite example and boundary cases."""

from datetime import date
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pyspark.sql import functions as F

from run import CUTOFF, HERE, extract, local_session, summarize, write_episodes, write_report
from synthetic import sources


class FollowUpTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spark = local_session()
        cls.addClassCleanup(cls.spark.stop)
        cls.stays, cls.visits = sources(cls.spark)
        cls.cohort = extract(cls.stays, cls.visits, CUTOFF).cache()
        cls.addClassCleanup(cls.cohort.unpersist)

    def test_patient_histories_match_sqlite(self):
        rows = (
            self.cohort.where("person_id IN ('P0082', 'P0099')")
            .orderBy("person_id", "episode_id")
            .collect()
        )
        # The numbered folder name cannot appear in a Python import statement.
        sqlite_episodes = import_module("01_relational.run").episodes
        self.assertEqual([row.asDict() for row in rows], sqlite_episodes())

    def test_person_and_discharge_totals(self):
        totals = self.cohort.agg(
            F.countDistinct("person_id"),
            F.countDistinct("episode_id"),
            F.count("*"),
            F.count("first_visit_day"),
            F.count("next_admission_day"),
        ).first()
        self.assertEqual(tuple(totals), (5700, 6000, 6000, 4140, 60))

    def test_report_matches_checked_in_csv(self):
        with TemporaryDirectory() as tmp:
            report = Path(tmp) / "follow_up.csv"
            write_report(summarize(self.cohort), report)
            self.assertEqual(report.read_bytes(), (HERE / "report/follow_up.csv").read_bytes())

    def test_row_level_fields_cannot_replace_the_report(self):
        with TemporaryDirectory() as tmp:
            report = Path(tmp) / "follow_up.csv"
            report.write_bytes(b"previous run")
            with self.assertRaisesRegex(ValueError, "reporting columns"):
                write_report(self.cohort, report)
            self.assertEqual(report.read_bytes(), b"previous run")

    def test_unexpected_columns_and_metadata_cannot_replace_parquet(self):
        one = self.cohort.where("episode_id = 'E0000'")
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "episodes"
            write_episodes(one, path)
            extra = one.withColumn("source_name", F.lit("fictional"))
            annotated = one.withMetadata("person_id", {"source_note": "fictional"})
            with self.assertRaisesRegex(ValueError, "columns"):
                write_episodes(extra, path)
            with self.assertRaisesRegex(ValueError, "metadata"):
                write_episodes(annotated, path)
            saved = self.spark.read.parquet(str(path))
            self.assertEqual(saved.collect(), one.collect())
            self.assertFalse(any(field.metadata for field in saved.schema))

    def test_unknown_status_cannot_be_counted_as_a_missed_visit(self):
        visits = self.visits.withColumn("status", F.lit("unmapped"))
        with self.assertRaisesRegex(ValueError, "invalid visit"):
            extract(self.stays, visits, CUTOFF)

    def test_window_edges_and_duplicate_records(self):
        index = date(2025, 6, 30)
        stay = ("P", "A", "cardiology", index, index, "home")
        later = date(2025, 7, 1)
        stays = self.spark.createDataFrame(
            [stay, stay, ("Q", "B", "cardiology", index, later, "home")],
            self.stays.schema,
        )
        visits = self.spark.createDataFrame(
            [
                ("P", "cardiology", index, "completed"),  # day 0
                ("P", "neurology", later, "completed"),
                ("P", "cardiology", later, "cancelled"),
                ("P", "cardiology", CUTOFF, "completed"),  # day 30
                ("P", "cardiology", CUTOFF, "completed"),
                ("Q", "cardiology", CUTOFF, "completed"),  # incomplete window
            ],
            self.visits.schema,
        )
        rows = extract(stays, visits, CUTOFF).select("episode_id", "first_visit_day")
        self.assertEqual([tuple(row) for row in rows.collect()], [("A", 30)])

    def test_first_visit_wins(self):
        # P0000 completed two January visits, on days 14 and 19.
        first = self.cohort.where("episode_id = 'E0000'").first()
        self.assertEqual(first.first_visit_day, 14)

    def test_conflicting_episode_rejected(self):
        stay = self.stays.where("episode_id = 'E0000'")
        conflict = stay.withColumn("person_id", F.lit("other"))
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            extract(stay.unionByName(conflict), self.visits, CUTOFF)

    def test_impossible_stay_rejected(self):
        stays = self.stays.withColumn("admitted_on", F.date_add("discharged_on", 1))
        with self.assertRaisesRegex(ValueError, "invalid"):
            extract(stays, self.visits, CUTOFF)


if __name__ == "__main__":
    unittest.main()
