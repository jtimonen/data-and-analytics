"""Small boundary cases for the same catalog query run against PhysioNet in CI."""

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pyspark.errors import AnalysisException
from pyspark.sql import SparkSession

from chart import plot_returns
from demo import download
from run import episodes, publish


class PublicOutputsTest(unittest.TestCase):
    def test_refuse_unverified_source(self):
        with TemporaryDirectory() as tmp, patch("demo.urlopen", return_value=BytesIO(b"wrong file")):
            with self.assertRaisesRegex(ValueError, "checksum"):
                download(Path(tmp))
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_chart_rejects_double_count_and_extra_fields(self):
        header = "discharge_location,discharges,ed_only,admission_only,both,neither"
        with TemporaryDirectory() as tmp:
            counts = Path(tmp) / "counts.csv"
            for contents in (header + "\nHOME,1,1,0,1,0", header + ",subject_id\nHOME,1,0,0,1,0,a"):
                counts.write_text(contents, encoding="utf-8")
                with self.assertRaises(ValueError):
                    plot_returns(counts, counts.with_suffix(".png"))


class CatalogTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        warehouse = TemporaryDirectory()
        cls.addClassCleanup(warehouse.cleanup)
        cls.spark = (SparkSession.builder.master("local[2]").appName("Hospital return tests")
                     .config("spark.ui.enabled", "false").config("spark.sql.shuffle.partitions", "2")
                     .config("spark.sql.warehouse.dir", warehouse.name).getOrCreate())
        cls.addClassCleanup(cls.spark.stop)
        cls.spark.sql("CREATE DATABASE hospital_test")
        cls.spark.sql("""
            CREATE TABLE hospital_test.admissions USING parquet AS SELECT * FROM VALUES
            ('a', '1', '2024-01-01 09:00:00', '2024-01-02 12:00:00', 'HOME', 0),
            ('a', '2', '2024-01-01 10:00:00', '2024-01-02 10:00:00', 'OTHER', 0),
            ('a', '3', '2024-01-03 12:00:00', '2024-01-04 12:00:00', 'HOME', 0),
            ('b', '4', '2024-01-01 09:00:00', '2024-01-02 12:00:00', 'HOME HEALTH CARE', 0),
            ('c', '5', '2024-01-02 11:00:00', '2024-01-02 12:00:00', 'HOME', 0),
            ('c', '6', '2024-02-01 12:00:00', '2024-02-02 12:00:00', 'HOME', 1),
            ('d', '7', '2024-01-01 11:00:00', '2024-01-02 12:00:00', 'HOME', 0),
            ('d', '8', '2024-02-01 12:00:01', '2024-02-02 12:00:00', NULL, 0)
            AS a(subject_id, hadm_id, admittime, dischtime, discharge_location, hospital_expire_flag)
        """)
        cls.spark.sql("""
            CREATE TABLE hospital_test.edstays USING parquet AS SELECT * FROM VALUES
            ('a', NULL, 'at discharge', '2024-01-02 12:00:00'),
            ('a', '1', 'same stay', '2024-01-02 12:00:01'),
            ('a', '3', 'next', '2024-01-03 12:00:00'),
            ('a', NULL, 'too late', '2024-02-03 12:00:01'),
            ('b', NULL, 'tie2', '2024-02-01 12:00:00'),
            ('b', NULL, 'tie1', '2024-02-01 12:00:00'),
            ('c', NULL, 'after admission', '2024-02-01 12:00:01')
            AS e(subject_id, hadm_id, stay_id, intime)
        """)

    def test_repeated_discharges_and_inclusive_cutoffs(self):
        rows = episodes(self.spark, "hospital_test.admissions", "hospital_test.edstays")
        self.assertEqual(
            [tuple(r) for r in rows.orderBy("hadm_id").collect()],
            [("a", "1", "HOME", "next", 24.0, 24.0),
             ("a", "3", "HOME", None, None, None),
             ("b", "4", "HOME HEALTH CARE", "tie1", 720.0, None),
             ("c", "5", "HOME", None, None, 720.0),
             ("d", "7", "HOME", None, None, None)],
        )

    def test_only_counts_are_written_and_previous_results_survive_retries(self):
        names = ("hospital_test.admissions", "hospital_test.edstays", "hospital_test.counts")
        publish(self.spark, *names)
        with self.assertRaises(AnalysisException):
            publish(self.spark, *names)
        counts = self.spark.table(names[-1]).orderBy("discharge_location")
        self.assertEqual(counts.columns, [
            "discharge_location", "discharges", "ed_only", "admission_only", "both", "neither",
        ])
        self.assertEqual([tuple(r) for r in counts.collect()], [
            ("HOME", 4, 0, 1, 1, 2), ("HOME HEALTH CARE", 1, 1, 0, 0, 0),
        ])

    def test_invalid_records_never_contribute_to_counts(self):
        for table, query, message in [
            ("admissions", "SELECT * FROM hospital_test.admissions UNION ALL "
             "SELECT * FROM hospital_test.admissions", "Duplicate hadm_id"),
            ("admissions", "SELECT 'a' subject_id, '1' hadm_id, 'bad' admittime, "
             "'2024-12-01' dischtime, 'HOME' discharge_location, 0 hospital_expire_flag", "invalid fields"),
            ("edstays", "SELECT * FROM hospital_test.edstays UNION ALL "
             "SELECT * FROM hospital_test.edstays", "Duplicate stay_id"),
            ("edstays", "SELECT 'b' subject_id, '1' hadm_id, 'x' stay_id, '2024-01-03' intime",
             "unknown admission"),
        ]:
            with self.subTest(message=message):
                tables = dict(admissions="hospital_test.admissions", edstays="hospital_test.edstays")
                self.spark.sql(query).createOrReplaceTempView("broken")
                tables[table] = "broken"
                with self.assertRaisesRegex(ValueError, message):
                    episodes(self.spark, **tables)
