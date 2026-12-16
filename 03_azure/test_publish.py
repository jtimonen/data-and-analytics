"""Exercise the reporting boundary without a running emulator."""

from io import StringIO
import unittest
from unittest.mock import Mock, patch

from azure.core.exceptions import ResourceExistsError
from azure.storage.blob import ContainerClient

from publish import REPORT, main, publish, validate


class PublishTest(unittest.TestCase):
    def setUp(self):
        self.payload = REPORT.read_bytes()
        self.container = Mock(spec=ContainerClient)
        self.container.get_container_properties.return_value.public_access = None
        self.blob = self.container.get_blob_client.return_value
        self.blob.download_blob.return_value.readall.return_value = self.payload

    def test_create_and_repeat(self):
        self.assertIn("Created", publish(self.container, self.payload))
        self.container.get_blob_client.assert_called_once_with("follow_up.csv")
        self.assertFalse(self.blob.upload_blob.call_args.kwargs["overwrite"])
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
        with self.assertRaisesRegex(ValueError, "missing month"):
            publish(self.container, b"\n".join(self.payload.splitlines()[:-2]))
        self.assertEqual(self.container.mock_calls, [])

    def test_custom_report_uses_its_own_date_range(self):
        payload = (
            "discharge_month,specialty,eligible,followed_up\n"
            "2027-01,syöpätaudit,12,8\n"
            "2026-12,syöpätaudit,11,5\n"
        ).encode()
        self.blob.download_blob.return_value.readall.return_value = payload
        publish(self.container, payload, specialties=["syöpätaudit"])
        self.container.get_blob_client.assert_called_once_with("reports/2026-12_2027-01/follow_up.csv")
        self.assertEqual(self.blob.upload_blob.call_args.args[0], payload)

    def test_custom_report_cannot_add_identifiers_or_drop_specialties(self):
        approved = ["surgery", "oncology"]
        rows = self.payload.splitlines()[:1] + [b"2024-12,surgery,12,8"]
        for invalid in (
            b"2024-12,P0123,1,1", b"2024-12,surgery,11,0", b"2024-13,oncology,8,2",
            b"2024-12,oncology,8,2\n2025-01,surgery,8,1",
        ):
            with self.subTest(row=invalid), self.assertRaises(ValueError):
                publish(self.container, b"\n".join([*rows, invalid]), specialties=approved)
        with self.assertRaises(ValueError):
            validate(self.payload.splitlines()[0], approved)
        self.assertEqual(self.container.mock_calls, [])

    def test_check_runs_without_storage(self):
        with patch("publish.ContainerClient") as client, patch("builtins.print") as output:
            main([str(REPORT), "--specialties", "cardiology", "neurology", "--check"])
            output.assert_called_once_with("Validated", "reports/2025-01_2025-06/follow_up.csv")
            client.from_connection_string.assert_not_called()

    def test_explicit_azure_destination_uses_existing_container(self):
        with patch("publish.AzureCliCredential") as auth, patch("publish.ContainerClient") as client:
            client.return_value.__enter__.return_value = self.container
            with patch("builtins.print"):
                main(["--account", "reports123", "--container", "example-reports"])
            client.assert_called_once_with(
                account_url="https://reports123.blob.core.windows.net",
                container_name="example-reports",
                credential=auth.return_value.__enter__.return_value,
            )
            self.container.create_container.assert_not_called()
            self.blob.upload_blob.assert_called_once()
            self.assertFalse(self.blob.upload_blob.call_args.kwargs["overwrite"])

    def test_public_container_rejected_before_upload(self):
        self.container.get_container_properties.return_value.public_access = "blob"
        with self.assertRaisesRegex(ValueError, "anonymous access"):
            publish(self.container, self.payload)
        self.container.get_blob_client.assert_not_called()

    def test_incomplete_or_invalid_destinations_do_not_connect(self):
        with patch("publish.ContainerClient") as client, patch("sys.stderr", new_callable=StringIO):
            for args in (
                ["--account", "reports123"],
                ["--container", "reports"],
                ["--account", "https://example.org", "--container", "reports"],
                ["--account", "reports123", "--container", "reports/subfolder"],
                [str(REPORT)],
            ):
                with self.subTest(args=args), self.assertRaises(SystemExit):
                    main(args)
            self.assertEqual(client.mock_calls, [])
