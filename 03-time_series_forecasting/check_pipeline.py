"""Exercise SQLite, Azurite and Spark MLlib with a new series and a revision."""

from argparse import Namespace
import csv
from pathlib import Path
import tempfile
import unittest
from uuid import uuid4

from forecast import local_session
from pipeline import refresh
from publish import storage


class PipelineTest(unittest.TestCase):
    def test_import_retry_and_correction(self):
        with tempfile.TemporaryDirectory() as folder, local_session() as spark:
            work = Path(folder)
            src = work / "incoming.csv"
            args = Namespace(work_dir=work, input=src, series="orders-" + uuid4().hex[:8],
                             statfin=False, account=None, container=None)
            rows = [f"{2020 + i // 12}-{1 + i % 12:02},{100 + i}" for i in range(60)]
            src.write_text("month,value\n" + "\n".join(rows) + "\n")
            first = refresh(args, spark)
            with (first / "forecast.csv").open() as file:
                forecast = list(csv.DictReader(file))
            self.assertEqual(len(forecast), 12)
            self.assertEqual(forecast[0]["month"], "2025-01")
            self.assertEqual(forecast[-1]["month"], "2025-12")
            self.assertTrue((first / "forecast.png").read_bytes().startswith(b"\x89PNG"))
            with (first / "metrics.csv").open() as file:
                metrics = list(csv.DictReader(file))
            self.assertEqual([r["model"] for r in metrics if r["selected"] == "True"], ["seasonal_trend"])
            self.assertAlmostEqual(float(forecast[0]["forecast"]), 160)
            self.assertEqual(first, refresh(args, spark))

            src.write_text("month,value\n2024-12,170\n2025-01,174\n")
            corrected = refresh(args, spark)
            self.assertNotEqual(first, corrected)
            self.assertIn("2024-12,159.0", (first / "history.csv").read_text())
            self.assertIn("2024-12,170.0", (corrected / "history.csv").read_text())
            with (corrected / "forecast.csv").open() as file:
                self.assertEqual(next(csv.DictReader(file))["month"], "2025-02")

            backtest = refresh(args, spark, through="2024-12")
            self.assertTrue(backtest.name.startswith("backtest-2024-12-"))
            with storage(None, None) as container:
                def read_blob(version, filename):
                    name = f"monthly/{args.series}/{version.name}/{filename}"
                    return container.download_blob(name).readall()

                self.assertEqual(read_blob(first, "forecast.csv"), (first / "forecast.csv").read_bytes())
                self.assertEqual(read_blob(corrected, "history.csv"), (corrected / "history.csv").read_bytes())
                past = read_blob(backtest, "history.csv")
                self.assertIn(b"2024-12,170.0", past)
                self.assertNotIn(b"2025-01", past)


if __name__ == "__main__":
    unittest.main()
