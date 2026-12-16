"""Reconcile the Spark extract with the SQLite example and boundary cases."""

import csv
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pyspark.sql import functions as F

from run import (
    CUTOFF, HERE, extract, local_session, read_counts, read_sources, run, summarize, write_episodes,
    write_report,
)
from sqlite.run import episodes as sqlite_episodes
from synthetic import sources


STAYS = """person_id,episode_id,specialty,admitted_on,discharged_on,destination
0007,041,"Pain, rehabilitation",2019-12-10,2019-12-12,home
0008,042,allergy,2031-02-01,2031-02-04,home
0008,043,allergy,2031-02-10,2031-02-11,transfer
0009,044,allergy,2031-03-19,2031-03-20,home
"""
VISITS = """person_id,specialty,visited_on,status
0007,"Pain, rehabilitation",2020-01-11,completed
0008,allergy,2031-02-16,completed
"""


class FollowUpTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spark = local_session()
        cls.addClassCleanup(cls.spark.stop)
        cls.stays, cls.visits = sources(cls.spark)
        cls.cohort = extract(cls.stays, cls.visits, CUTOFF).cache()
        cls.addClassCleanup(cls.cohort.unpersist)

    def test_external_csv_to_parquet_and_summary(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "stays.csv").write_text(STAYS)
            (root / "visits.csv").write_text(VISITS)
            output = root / "export"
            run(self.spark, root, date(2031, 3, 31), output)
            saved = self.spark.read.parquet(str(output / "episodes"))
            self.assertEqual(
                saved.orderBy("episode_id").select(
                    "person_id", "episode_id", "first_visit_day", "next_admission_day"
                ).collect(),
                [("0007", "041", 30, None), ("0008", "042", None, 6)],
            )
            expected = (
                "discharge_month,specialty,eligible,followed_up\n"
                '2019-12,"Pain, rehabilitation",1,1\n'
                "2031-02,allergy,1,0\n"
            )
            self.assertEqual((output / "follow_up.csv").read_text(), expected)
            with (output / "rates.csv").open(newline="", encoding="utf-8") as file:
                first, second = csv.DictReader(file)
            self.assertEqual(float(first["observed_pct"]), 100)
            self.assertEqual(float(first["standardised_pct"]), 100)
            self.assertEqual(float(second["observed_pct"]), 0)
            self.assertEqual(second["standardised_pct"], "")
            self.assertTrue((output / "rates.png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))
            with self.assertRaises(FileExistsError):
                run(self.spark, root, date(2031, 4, 30), output)
            self.assertEqual((output / "follow_up.csv").read_text(), expected)

    def test_import_only_complete_unique_monthly_counts(self):
        counts = read_counts(self.spark, HERE / "report/follow_up.csv")
        self.assertEqual(counts.orderBy("discharge_month", "specialty").collect(),
                         summarize(self.cohort).collect())
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "counts.csv"
            for rows in ("2025-01,a,2,1\n" * 2, "2025-01,a,2,3", "2025-01,a,0,0",
                         "2025-13,a,2,1", "2025-01,a,2.5,1"):
                with self.subTest(rows=rows), self.assertRaises(ValueError):
                    path.write_text("discharge_month,specialty,eligible,followed_up\n" + rows)
                    read_counts(self.spark, path)

    def test_external_csv_validation(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "export"
            for visits, reason in [
                (VISITS.replace("person_id,specialty", "specialty,person_id"), "header"),
                (VISITS.replace("status", "status,name"), "header"),
                (VISITS.replace("2020-01-11", "2020-1-11"), "invalid visit"),
                (VISITS.replace("2020-01-11", "2020-02-30"), "invalid visit"),
            ]:
                with self.subTest(visits=visits):
                    (root / "stays.csv").write_text(STAYS)
                    (root / "visits.csv").write_text(visits)
                    with self.assertRaisesRegex(ValueError, reason):
                        run(self.spark, root, date(2031, 3, 31), output)
                    self.assertFalse(output.exists())

    def test_patient_histories_match_sqlite(self):
        rows = (
            self.cohort.where("person_id IN ('P0082', 'P0099')")
            .orderBy("person_id", "episode_id")
            .collect()
        )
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
