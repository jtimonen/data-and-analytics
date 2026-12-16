"""Integration check against local Azurite. Requires R, ggplot2 and ragg."""

from argparse import Namespace
import csv
from pathlib import Path
import tempfile
import unittest
from uuid import uuid4

from pipeline import refresh


class PipelineTest(unittest.TestCase):
    def test_import_retry_and_correction(self):
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            src = work / "incoming.csv"
            args = Namespace(work_dir=work, input=src, series="orders-" + uuid4().hex[:8],
                             statfin=False, account=None, container=None)
            rows = [f"{2020 + i // 12}-{1 + i % 12:02},{100 + i}" for i in range(60)]
            src.write_text("month,value\n" + "\n".join(rows) + "\n")
            first = refresh(args)
            with (first / "forecast.csv").open() as file:
                forecast = list(csv.DictReader(file))
            self.assertEqual(len(forecast), 12)
            self.assertEqual(forecast[0]["month"], "2025-01")
            self.assertEqual(forecast[-1]["month"], "2025-12")
            self.assertTrue((first / "forecast.png").read_bytes().startswith(b"\x89PNG"))
            self.assertEqual(first, refresh(args))

            src.write_text("month,value\n2024-12,170\n2025-01,174\n")
            corrected = refresh(args)
            self.assertNotEqual(first, corrected)
            self.assertIn("2024-12,159.0", (first / "history.csv").read_text())
            self.assertIn("2024-12,170.0", (corrected / "history.csv").read_text())
            with (corrected / "forecast.csv").open() as file:
                self.assertEqual(next(csv.DictReader(file))["month"], "2025-02")


if __name__ == "__main__":
    unittest.main()
