"""Publish the synthetic aggregate to the local Azure Blob Storage emulator."""

import csv
from io import StringIO
from pathlib import Path
import re

from azure.core.exceptions import ResourceExistsError, ServiceRequestError
from azure.storage.blob import ContainerClient, ContentSettings

REPORT = Path(__file__).resolve().parents[1] / "02_pyspark/report/follow_up.csv"
HEADER = ["discharge_month", "specialty", "eligible", "followed_up"]
EXPECTED = {
    (f"2025-{month:02d}", specialty)
    for month in range(1, 7)
    for specialty in ("cardiology", "neurology")
}


def validate(payload: bytes) -> None:
    """Require one aggregate per expected month and specialty before any I/O."""
    rows = csv.reader(StringIO(payload.decode("utf-8")), strict=True)
    if next(rows, None) != HEADER:
        raise ValueError("Expected the four aggregate columns in order")
    seen = set()
    for line, row in enumerate(rows, start=2):
        if len(row) != len(HEADER):
            raise ValueError(f"Row {line} has the wrong number of columns")
        month, specialty, eligible, followed_up = row
        key = (month, specialty)
        if key not in EXPECTED or key in seen:
            raise ValueError(f"Unexpected or duplicate month and specialty on row {line}")
        seen.add(key)
        if not all(re.fullmatch(r"0|[1-9][0-9]{0,8}", n) for n in (eligible, followed_up)):
            raise ValueError(f"Invalid count on row {line}")
        if int(eligible) == 0 or int(followed_up) > int(eligible):
            raise ValueError(f"Inconsistent counts on row {line}")
    if seen != EXPECTED:
        raise ValueError("Incomplete report")


def publish(container: ContainerClient, payload: bytes) -> str:
    validate(payload)
    try:
        container.create_container()
    except ResourceExistsError:
        pass
    blob = container.get_blob_client(REPORT.name)
    try:
        blob.upload_blob(
            payload, overwrite=False, content_settings=ContentSettings(content_type="text/csv")
        )
        status = "Created"
    except ResourceExistsError:
        status = "Unchanged"
    if blob.download_blob().readall() != payload:
        raise ValueError("Blob differs from the report. Refusing to overwrite it.")
    return f"{status} and verified {blob.url}"


if __name__ == "__main__":
    # Use the emulator's built-in loopback endpoint and a supported REST version.
    with ContainerClient.from_connection_string(
        "UseDevelopmentStorage=true",
        container_name="synthetic-reports",
        api_version="2023-11-03",
        retry_total=0,
    ) as client:
        try:
            print(publish(client, REPORT.read_bytes()))
        except ServiceRequestError as exc:
            raise SystemExit("Start Azurite Blob on 127.0.0.1:10000 first.") from exc
