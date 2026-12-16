"""Validate monthly hospital follow-up counts and upload CSVs to Azure Blob Storage."""

import argparse
from collections.abc import Collection
from contextlib import contextmanager
import csv
from io import StringIO
from pathlib import Path
import re

from azure.core.exceptions import AzureError, ResourceExistsError, ServiceRequestError
from azure.identity import AzureCliCredential
from azure.storage.blob import ContainerClient, ContentSettings

REPORT = Path(__file__).resolve().parents[1] / "02-hospital_follow_up/report/follow_up.csv"
HEADER = ["discharge_month", "specialty", "eligible", "followed_up"]
SAMPLE_MONTHS = {f"2025-{month:02d}" for month in range(1, 7)}
SAMPLE_SPECIALTIES = {"cardiology", "neurology"}


def validate(payload: bytes, specialties: Collection[str] | None = None) -> str:
    """Validate the counts and derive a blob name from the months in the CSV."""
    allowed = SAMPLE_SPECIALTIES if specialties is None else set(specialties)
    if not allowed or any(
        not name.strip() or name != name.strip() or not name.isprintable()
        or len(name.encode("utf-8")) > 128 for name in allowed
    ):
        raise ValueError("Provide specialty names of 1–128 UTF-8 bytes")
    rows = csv.reader(StringIO(payload.decode("utf-8")), strict=True)
    if next(rows, None) != HEADER:
        raise ValueError("Expected the four aggregate columns in order")
    seen = {}
    for line, row in enumerate(rows, start=2):
        if len(row) != len(HEADER):
            raise ValueError(f"Row {line} has the wrong number of columns")
        month, specialty, eligible, followed_up = row
        if not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", month) or month.startswith("0000"):
            raise ValueError(f"Expected YYYY-MM on row {line}")
        if specialty not in allowed:
            raise ValueError(f"Unexpected specialty on row {line}")
        group = seen.setdefault(month, set())
        if specialty in group:
            raise ValueError(f"Duplicate month and specialty on row {line}")
        group.add(specialty)
        if not all(re.fullmatch(r"0|[1-9][0-9]{0,8}", n) for n in (eligible, followed_up)):
            raise ValueError(f"Invalid count on row {line}")
        if int(eligible) == 0 or int(followed_up) > int(eligible):
            raise ValueError(f"Inconsistent counts on row {line}")
    if not seen or any(group != allowed for group in seen.values()):
        raise ValueError("Expected every approved specialty in each month of the CSV")
    if specialties is None:
        if set(seen) != SAMPLE_MONTHS:
            raise ValueError("Unexpected or missing month in the sample follow_up.csv")
        return REPORT.name
    return f"reports/{min(seen)}_{max(seen)}/follow_up.csv"


def validate_location(account, container):
    if (account is None) != (container is None):
        raise ValueError("--account and --container must be supplied together")
    if account is not None:
        if not re.fullmatch(r"[a-z0-9]{3,24}", account):
            raise ValueError("Invalid Azure storage account name")
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,61}[a-z0-9]", container) or "--" in container:
            raise ValueError("Invalid Azure container name")


@contextmanager
def storage(account, container):
    """Use Azurite unless a private Azure container is explicitly selected."""
    validate_location(account, container)
    if account:
        with AzureCliCredential() as credential, ContainerClient(
            account_url=f"https://{account}.blob.core.windows.net",
            container_name=container, credential=credential,
        ) as client:
            yield client
        return
    with ContainerClient.from_connection_string(
        "UseDevelopmentStorage=true", container_name="analytics-reports",
        api_version="2023-11-03", retry_total=0,
    ) as client:
        try:
            client.create_container()
        except ResourceExistsError:
            pass
        except ServiceRequestError as exc:
            raise SystemExit("Start Azurite Blob on 127.0.0.1:10000 first.") from exc
        yield client


def put_verified(container, name, payload, content_type="text/csv"):
    """Read back the stored object before processing it or reporting success."""
    if container.get_container_properties().public_access is not None:
        raise ValueError("The destination container permits anonymous access")
    blob = container.get_blob_client(name)
    try:
        blob.upload_blob(
            payload, overwrite=False, content_settings=ContentSettings(content_type=content_type)
        )
        status = "Created"
    except ResourceExistsError:
        status = "Unchanged"
    downloaded = blob.download_blob().readall()
    if downloaded != payload:
        raise ValueError(f"Stored blob {name} differs from the supplied data. Refusing to overwrite it.")
    return status, downloaded


def publish(container: ContainerClient, payload: bytes, *, specialties=None) -> str:
    name = validate(payload, specialties)
    status, _ = put_verified(container, name, payload)
    return f"{status} and verified {name}"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check or upload monthly follow-up counts. Defaults to local Azurite.")
    parser.add_argument("report", metavar="counts_csv", type=Path, nargs="?", help="follow_up.csv (defaults to the sample)")
    parser.add_argument("--specialties", nargs="+", help="specialties expected in every month of the supplied CSV")
    parser.add_argument("--check", action="store_true", help="validate without using storage")
    parser.add_argument("--account", help="Azure storage account name")
    parser.add_argument("--container", help="existing private Azure container")
    args = parser.parse_args(argv)
    if bool(args.report) != bool(args.specialties):
        parser.error("Provide both a custom CSV and --specialties, or neither for the sample")
    try:
        validate_location(args.account, args.container)
    except ValueError as exc:
        parser.error(str(exc))
    payload = (args.report or REPORT).read_bytes()
    name = validate(payload, args.specialties)
    if args.check:
        print("Validated", name)
        return
    with storage(args.account, args.container) as client:
        status, _ = put_verified(client, name, payload)
        print(f"{status} and verified {name}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, csv.Error, AzureError) as exc:
        raise SystemExit(str(exc)) from exc
