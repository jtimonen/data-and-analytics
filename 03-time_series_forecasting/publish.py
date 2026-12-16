"""Publish and verify immutable monthly snapshots in Azure Blob Storage or Azurite."""

from contextlib import contextmanager
import re

from azure.core.exceptions import ResourceExistsError, ServiceRequestError
from azure.identity import AzureCliCredential
from azure.storage.blob import ContainerClient, ContentSettings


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
