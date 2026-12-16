"""Exercise the reporting boundary without a running emulator."""

import unittest
from unittest.mock import Mock

from azure.core.exceptions import ResourceExistsError
from azure.storage.blob import ContainerClient

from publish import REPORT, publish


class PublishTest(unittest.TestCase):
    def setUp(self):
        self.payload = REPORT.read_bytes()
        self.container = Mock(spec=ContainerClient)
        self.blob = self.container.get_blob_client.return_value
        self.blob.download_blob.return_value.readall.return_value = self.payload

    def test_create_and_repeat(self):
        self.assertIn("Created", publish(self.container, self.payload))
        self.container.get_blob_client.assert_called_once_with("follow_up.csv")
        self.assertFalse(self.blob.upload_blob.call_args.kwargs["overwrite"])
        self.container.create_container.side_effect = ResourceExistsError()
        self.blob.upload_blob.side_effect = ResourceExistsError()
        self.assertIn("Unchanged", publish(self.container, self.payload))
        self.assertEqual(self.blob.download_blob.call_count, 2)

    def test_conflict(self):
        self.blob.upload_blob.side_effect = ResourceExistsError()
        self.blob.download_blob.return_value.readall.return_value = b"different contents"
        with self.assertRaisesRegex(ValueError, "Refusing to overwrite"):
            publish(self.container, self.payload)
        self.blob.upload_blob.assert_called_once()

    def test_invalid_input_never_reaches_storage(self):
        header, first, *rest = self.payload.splitlines()
        for reason, changes in {
            "identifier column": [header + b",person_id", first],
            "extra field": [header, first + b",P001"],
            "duplicate": [header, first, first],
            "missing": [header],
            "wrong month": [header, b"2025-07,cardiology,800,640"],
            "unknown specialty": [header, b"2025-01,other,800,640"],
            "empty denominator": [header, b"2025-01,cardiology,0,0"],
            "fraction": [header, b"2025-01,cardiology,800,640.5"],
            "negative": [header, b"2025-01,cardiology,800,-1"],
            "too many visits": [header, b"2025-01,cardiology,800,801"],
        }.items():
            with self.subTest(reason=reason), self.assertRaises(ValueError):
                publish(self.container, b"\n".join(changes + rest))
        self.assertEqual(self.container.mock_calls, [])
