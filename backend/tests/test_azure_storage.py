"""Tests for the storage location that downloads are limited to."""

from collections.abc import Generator
from unittest.mock import MagicMock, patch

import pytest

from app.config import config
from app.services.azure_storage import download_blob_with_managed_identity, upload_blob_with_managed_identity

ACCOUNT_URL = f"https://{config.AZURE_STORAGE_ACCOUNT}.blob.core.windows.net"
CONTAINER_URL = f"{ACCOUNT_URL}/{config.AZURE_STORAGE_CONTAINER}"


@pytest.fixture
def storage_client() -> Generator[MagicMock]:
    with (
        patch("app.services.azure_storage.DefaultAzureCredential"),
        patch("app.services.azure_storage.BlobServiceClient") as client,
    ):
        client.return_value.get_blob_client.return_value.download_blob.return_value.readall.return_value = b"%PDF"
        yield client


def test_an_uploaded_pdf_can_be_downloaded_again(storage_client: MagicMock) -> None:
    blob_url = upload_blob_with_managed_identity(b"%PDF", "decision.pdf")
    uploaded_to = storage_client.return_value.get_blob_client.call_args

    assert download_blob_with_managed_identity(blob_url) == b"%PDF"
    assert storage_client.call_args.kwargs["account_url"] == ACCOUNT_URL
    assert storage_client.return_value.get_blob_client.call_args == uploaded_to


@pytest.mark.parametrize(
    "blob_url",
    [
        f"https://other.blob.core.windows.net/{config.AZURE_STORAGE_CONTAINER}/decision.pdf",
        f"https://{config.AZURE_STORAGE_ACCOUNT}.blob.storage.example/{config.AZURE_STORAGE_CONTAINER}/decision.pdf",
        f"{ACCOUNT_URL}/other/decision.pdf",
        f"{CONTAINER_URL}/../other/decision.pdf",
        f"{CONTAINER_URL}/case-analysis/../../other/decision.pdf",
        f"{CONTAINER_URL.replace('https', 'http')}/decision.pdf",
        CONTAINER_URL,
        "decision.pdf",
    ],
)
def test_downloads_are_limited_to_the_configured_container(storage_client: MagicMock, blob_url: str) -> None:
    with pytest.raises(ValueError, match="URL"):
        download_blob_with_managed_identity(blob_url)

    storage_client.assert_not_called()
