"""Test the source side without sending private data or starting a job."""
import csv
from io import BytesIO, StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

import deliver

HERE = Path(__file__).parent


class DeliveryTest(unittest.TestCase):
    def test_export_with_repeated_headers_and_private_fields(self):
        names = ["Activity ID", "Activity Date", "Activity Type", "Note", "Distance",
                 "Elapsed Time", "Moving Time", "Elevation Gain", "Elapsed Time"]
        names += [f"field{i}" for i in range(8)] + ["Distance"]
        values = ["122", "6 Jan 2025, 09:00:00", "Run", "Private\nnote", "5.0",
                  "2000", "1800", "10", "2000"] + [""] * 8 + ["5000"]
        with TemporaryDirectory() as folder:
            path = Path(folder) / "export.csv"
            with path.open("w", newline="") as src:
                csv.writer(src).writerows([names, values])
            data = deliver.csv_summary(path).decode()
        header, row = csv.reader(StringIO(data))
        self.assertEqual(header, list(deliver.CSV_FIELDS))
        self.assertEqual(row, values[:3] + ["2000", "1800", "5000", "10"])

    def test_paginated_response_does_not_forward_routes(self):
        rows = json.loads((HERE / "sample/activities.json").read_text())
        pages = [BytesIO(json.dumps([dict(row, map={"polyline": "private"})]).encode())
                 for row in rows] + [BytesIO(b"[]")]
        with patch("deliver.urlopen", side_effect=pages) as fetch:
            result = deliver.json_summary(deliver.recent(7, "test"))
        self.assertEqual(json.loads(result), rows)
        queries = [parse_qs(urlparse(call.args[0].full_url).query) for call in fetch.call_args_list]
        self.assertEqual([q["page"][0] for q in queries], ["1", "2", "3", "4"])
        self.assertEqual(len({q["before"][0] for q in queries}), 1)
        self.assertIsNone(deliver.json_summary([]))

    def test_delivery_paths_are_stable_across_retries(self):
        uploads = []

        def copy(command, **kwargs):
            self.assertEqual(command[:3], ["databricks", "fs", "cp"])
            self.assertNotIn("--overwrite", command)
            uploads.append((Path(command[3]).read_bytes(), command[4]))

        with patch("deliver.subprocess.run", side_effect=copy):
            for payload in [b"first", b"first", b"second"]:
                deliver.deliver(payload, ".csv", "workouts")
        self.assertEqual(uploads[0], uploads[1])
        self.assertNotEqual(uploads[0][1], uploads[2][1])
        self.assertTrue(uploads[0][1].startswith(deliver.VOLUME + "/"))


if __name__ == "__main__":
    unittest.main()
