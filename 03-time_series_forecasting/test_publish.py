"""Check snapshot storage and the forecast scoring calculation without network access."""

from contextlib import closing
from pathlib import Path
import re
import sqlite3
import unittest
from unittest.mock import Mock, patch

from azure.core.exceptions import ResourceExistsError
from azure.storage.blob import ContainerClient

from publish import put_verified, storage


class PublishTest(unittest.TestCase):
    def setUp(self):
        self.payload = b"month,forecast\n2026-01,200.5\n"
        self.name = "monthly/orders/mllib-v1-0123456789abcdef/forecast.csv"
        self.container = Mock(spec=ContainerClient)
        self.container.get_container_properties.return_value.public_access = None
        self.blob = self.container.get_blob_client.return_value
        self.blob.download_blob.return_value.readall.return_value = self.payload

    def test_create_and_repeat(self):
        self.assertEqual(put_verified(self.container, self.name, self.payload), ("Created", self.payload))
        self.container.get_blob_client.assert_called_once_with(self.name)
        self.assertFalse(self.blob.upload_blob.call_args.kwargs["overwrite"])
        self.blob.upload_blob.side_effect = ResourceExistsError()
        self.assertEqual(put_verified(self.container, self.name, self.payload), ("Unchanged", self.payload))
        self.assertEqual(self.blob.download_blob.call_count, 2)

    def test_conflict(self):
        self.blob.upload_blob.side_effect = ResourceExistsError()
        self.blob.download_blob.return_value.readall.return_value = b"different contents"
        with self.assertRaisesRegex(ValueError, "Refusing to overwrite"):
            put_verified(self.container, self.name, self.payload)
        self.blob.upload_blob.assert_called_once()

    def test_default_destination_is_azurite(self):
        with patch("publish.ContainerClient.from_connection_string") as connect:
            connect.return_value.__enter__.return_value = self.container
            with storage(None, None) as destination:
                put_verified(destination, self.name, self.payload)
            self.assertEqual(connect.call_args.args[0], "UseDevelopmentStorage=true")
            self.container.get_blob_client.assert_called_once_with(self.name)
            self.assertEqual(self.blob.upload_blob.call_args.args[0], self.payload)

    def test_explicit_azure_destination_uses_existing_container(self):
        with patch("publish.AzureCliCredential") as auth, patch("publish.ContainerClient") as client:
            client.return_value.__enter__.return_value = self.container
            with storage("forecasts123", "example-forecasts") as destination:
                put_verified(destination, self.name, self.payload)
            client.assert_called_once_with(
                account_url="https://forecasts123.blob.core.windows.net",
                container_name="example-forecasts",
                credential=auth.return_value.__enter__.return_value,
            )
            self.container.create_container.assert_not_called()
            self.blob.upload_blob.assert_called_once()
            self.assertFalse(self.blob.upload_blob.call_args.kwargs["overwrite"])

    def test_public_container_rejected_before_upload(self):
        self.container.get_container_properties.return_value.public_access = "blob"
        with self.assertRaisesRegex(ValueError, "anonymous access"):
            put_verified(self.container, self.name, self.payload)
        self.container.get_blob_client.assert_not_called()

    def test_incomplete_or_invalid_destinations_do_not_connect(self):
        with patch("publish.ContainerClient") as client:
            for args in (
                ("forecasts123", None),
                (None, "forecasts"),
                ("https://example.org", "forecasts"),
                ("forecasts123", "forecasts/subfolder"),
            ):
                with self.subTest(args=args), self.assertRaises(ValueError), storage(*args):
                    self.fail("Unexpected connection")
            self.assertEqual(client.mock_calls, [])


class ScoreForecastTest(unittest.TestCase):
    def test_only_observed_forecast_months_contribute_to_mae(self):
        # Replace the Synapse file readers, then run the same join and window function locally.
        sql = Path(__file__).with_name("score_forecast.sql").read_text()
        for source in ("forecast", "history"):
            self.assertIn(f"/monthly/<series>/<{source}-version>/{source}.csv", sql)
        sql = re.sub(
            r"OPENROWSET\(.*?/(forecast|history)\.csv'.*?\) WITH \(.*?\) AS ",
            r"\1 AS ", sql, flags=re.DOTALL,
        )
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript("""
                CREATE TABLE forecast (month TEXT, forecast REAL);
                CREATE TABLE history (month TEXT, value REAL);
                INSERT INTO forecast VALUES ('2026-01', 10.5), ('2026-02', 20), ('2026-03', 30);
                INSERT INTO history VALUES ('2025-12', 8);
            """)
            self.assertEqual(db.execute(sql).fetchall(), [])
            db.execute("INSERT INTO history VALUES ('2026-02', 23), ('2026-01', 9.5)")
            self.assertEqual(db.execute(sql).fetchall(), [
                ("2026-01", 9.5, 10.5, 1, 2),
                ("2026-02", 23, 20, 3, 2),
            ])
