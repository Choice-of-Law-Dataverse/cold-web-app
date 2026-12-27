"""
Azure Blob Storage helper for downloading and uploading files using managed identity.
"""

import logging
import uuid
from datetime import UTC, datetime
from urllib.parse import urlparse

from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient, ContentSettings

from app.case_analyzer import extract_text_from_pdf
from app.config import config

logger = logging.getLogger(__name__)


def download_blob_with_managed_identity(blob_url: str) -> bytes:
    """
    Download a blob from the configured Azure Storage container using managed identity (DefaultAzureCredential).

    Args:
        blob_url: Full URL to the blob, as returned by `upload_blob_with_managed_identity`

    Returns:
        bytes: The blob content

    Raises:
        ValueError: If the URL is invalid or names a blob outside the configured account and container
        Exception: If download fails
    """

    parsed = urlparse(blob_url)
    if not parsed.scheme or not parsed.netloc:
        raise ValueError(f"Invalid blob URL: {blob_url}")

    if parsed.scheme != "https":
        raise ValueError(f"Only HTTPS URLs are supported for Azure blob storage: {blob_url}")

    account_name = config.AZURE_STORAGE_ACCOUNT
    account_host = f"{account_name}.blob.core.windows.net"
    if parsed.netloc != account_host:
        raise ValueError(f"Blob URL is outside the configured storage account: {blob_url}")

    account_url = f"https://{account_host}"

    # Path format: /container/blob/path/to/file.pdf
    path_parts = parsed.path.lstrip("/").split("/", 1)
    if len(path_parts) < 2:
        raise ValueError(f"Invalid blob path in URL: {blob_url}")

    container_name = path_parts[0]
    blob_name = path_parts[1]
    if container_name != config.AZURE_STORAGE_CONTAINER or {".", ".."} & set(blob_name.split("/")):
        raise ValueError(f"Blob URL is outside the configured storage container: {blob_url}")

    logger.debug(
        "Parsed blob URL: account=%s, container=%s, blob=%s",
        account_name,
        container_name,
        blob_name,
    )

    try:
        credential = DefaultAzureCredential()

        blob_service_client = BlobServiceClient(account_url=account_url, credential=credential)

        blob_client = blob_service_client.get_blob_client(container=container_name, blob=blob_name)

        # Check if blob exists first
        if not blob_client.exists():
            logger.error("Blob does not exist: %s", blob_url)
            raise ValueError(f"Blob does not exist in storage: {blob_url}")

        blob_data = blob_client.download_blob().readall()
        logger.debug("Downloaded blob size: %d bytes from %s", len(blob_data), blob_url)

        if not blob_data:
            logger.error("Downloaded blob is empty: %s", blob_url)
            raise ValueError(f"Downloaded blob is empty: {blob_url}")

        return blob_data

    except Exception as e:
        logger.exception("Failed to download blob from %s: %s", blob_url, str(e))
        raise


def upload_blob_with_managed_identity(
    pdf_bytes: bytes,
    filename: str,
) -> str:
    """
    Upload a PDF to Azure Storage using managed identity.

    Args:
        pdf_bytes: PDF file content as bytes
        filename: Original filename (used to generate unique blob name)

    Returns:
        str: Full Azure blob URL

    Raises:
        Exception: If upload fails
    """
    storage_account = config.AZURE_STORAGE_ACCOUNT
    container = config.AZURE_STORAGE_CONTAINER
    account_url = f"https://{storage_account}.blob.core.windows.net"

    # Generate unique blob name with timestamp and UUID
    timestamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    unique_id = str(uuid.uuid4())[:8]
    file_extension = filename.rsplit(".", 1)[-1] if "." in filename else "pdf"
    blob_name = f"case-analysis/{timestamp}_{unique_id}.{file_extension}"

    try:
        credential = DefaultAzureCredential()
        blob_service_client = BlobServiceClient(account_url=account_url, credential=credential)
        blob_client = blob_service_client.get_blob_client(container=container, blob=blob_name)

        blob_client.upload_blob(pdf_bytes, overwrite=False, content_settings=ContentSettings(content_type="application/pdf"))

        blob_url = f"{account_url}/{container}/{blob_name}"

        return blob_url

    except Exception as e:
        logger.exception("Failed to upload blob: %s", str(e))
        raise


def get_text_from_blob(blob_url: str) -> str:
    """
    Download a PDF from Azure blob storage and extract text.

    Args:
        blob_url: Full URL to the PDF blob

    Returns:
        str: Extracted text from the PDF

    Raises:
        ValueError: If PDF extraction fails
        Exception: If download fails
    """
    pdf_bytes = download_blob_with_managed_identity(blob_url)
    return extract_text_from_pdf(pdf_bytes)
