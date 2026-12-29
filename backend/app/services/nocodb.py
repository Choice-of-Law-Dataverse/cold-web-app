import logging
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from typing import Any

import requests

from app.services.http_session_manager import http_session_manager

logger = logging.getLogger(__name__)

COURT_DECISIONS_TABLE_ID = "mdmls7kc3a3w1vu"
JURISDICTIONS_TABLE_ID = "mifmhrp3j91oao8"
COURT_DECISIONS_JURISDICTIONS_FIELD_ID = "c2rumo81p8xw0pg"
COURT_DECISIONS_PDF_FIELD_ID = "ciw1ko4kixrlep0"


class WriteOutcomeUnknownError(Exception):
    """Raised when NocoDB may have saved a change without confirming it."""


@contextmanager
def _confirmed_write() -> Generator[None]:
    """Tell a write NocoDB refused from one it may have saved.

    A 4xx response is a refusal and propagates as it is. Any other failure, such as a
    timeout, a 5xx response or an unreadable reply, can follow a saved change.

    Raises:
        WriteOutcomeUnknownError: the change may or may not have been saved.
    """
    try:
        yield
    except requests.RequestException as e:
        if isinstance(e, requests.HTTPError) and e.response is not None and e.response.status_code < 500:
            raise
        raise WriteOutcomeUnknownError("NocoDB did not confirm whether the change was saved") from e


class NocoDBService:
    def __init__(self, base_url: str, api_token: str | None = None) -> None:
        if not base_url:
            raise ValueError("NocoDB base URL not configured")
        self.base_url = base_url.rstrip("/")
        self.api_root = self.base_url.split("/api/", 1)[0]
        self.headers: dict[str, str] = {}
        if api_token:
            # X nocodb API token header
            self.headers["xc-token"] = api_token
        # Use singleton HTTP session manager for connection pooling
        self.session = http_session_manager.get_session()

    def wake(self) -> None:
        """Send NocoDB a request that reads no data, so that it starts if it was shut down for lack of use."""
        self.session.get(f"{self.api_root}/api/v1/health").raise_for_status()

    def _records_url(self, table_id: str) -> str:
        return f"{self.api_root}/api/v2/tables/{table_id}/records"

    def get_row(self, table_id: str, record_id: str, fields: Sequence[str] | None = None) -> dict[str, Any]:
        """
        Fetch a specific row from NocoDB: the given fields, or by default the full record data and metadata.

        Naming the fields spares NocoDB from resolving every linked record of the row.
        """
        logger.debug("Fetching row %s from table %s in NocoDB", record_id.strip(), table_id.strip())
        url = f"{self._records_url(table_id)}/{record_id}"
        logger.debug("NocoDBService.get_row: GET %s", url)
        params = {"fields": ",".join(fields)} if fields else None
        resp = self.session.get(url, headers=self.headers, params=params)
        logger.debug("Response from nocoDB: %s %s", resp.status_code, resp.text.strip())
        resp.raise_for_status()
        payload = resp.json()
        logger.debug("NocoDBService.get_row response payload: %s", payload)
        # return full payload directly
        return payload

    def list_rows(
        self,
        table_id: str,
        filters: Sequence[Any] | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """
        Fetch records for a given table via NocoDB API, applying optional filters and paging through all pages.
        """
        records: list[dict[str, Any]] = []
        offset = 0
        # build where parameter if filters provided
        where_clauses: list[str] = []
        if filters:
            for f in filters:
                col = getattr(f, "column", None)
                val = getattr(f, "value", None)
                # choose operator
                op = "ct" if isinstance(val, str) else "eq"
                # escape comma or parentheses in val?
                if col is not None and val is not None:
                    where_clauses.append(f"({col},{op},{val})")
        where_param = "~and".join(where_clauses) if where_clauses else None
        while True:
            url = self._records_url(table_id)
            params: dict[str, Any] = {"limit": limit, "offset": offset}
            if where_param:
                params["where"] = where_param
            logger.debug("NocoDBService.list_rows: GET %s with params %s", url, params)
            resp = self.session.get(url, headers=self.headers, params=params)
            resp.raise_for_status()
            payload = resp.json()
            # extract batch results
            if isinstance(payload, dict):
                batch_raw = payload.get("list") or payload.get("data") or []
                batch = batch_raw if isinstance(batch_raw, list) else []
                # check pageInfo for last page
                page_info = payload.get("pageInfo", {})
                is_last = page_info.get("isLastPage", False)
            elif isinstance(payload, list):
                batch = payload
                is_last = True
            else:
                break
            if not batch:
                break
            records.extend([entry for entry in batch if isinstance(entry, dict)])
            if is_last or len(batch) < limit:
                break
            offset += limit
        return records

    def create_row(self, table_id: str, data: dict[str, Any]) -> dict[str, Any]:
        """
        Create a new record in NocoDB via API.
        Returns the created record with its ID and metadata.
        """
        logger.debug("Creating row in table %s with data: %s", table_id, data)
        url = self._records_url(table_id)
        with _confirmed_write():
            resp = self.session.post(url, headers=self.headers, json=data)
            logger.debug("Create row response: %s %s", resp.status_code, resp.text[:200])
            resp.raise_for_status()
            result = resp.json()
            if not isinstance(result, dict):
                raise WriteOutcomeUnknownError("NocoDB did not return the created record")
            return result

    def update_row(self, table_id: str, record_id: int, data: dict[str, Any]) -> dict[str, Any]:
        """
        Update the given fields of one record via the v2 API, leaving its other fields unchanged.

        NocoDB takes the record ID in the body; it has no PATCH route with the ID in the path.

        Reference: https://nocodb.com/apis/v2/data

        Raises:
            requests.HTTPError: NocoDB refused the change.
            WriteOutcomeUnknownError: the change may or may not have been saved.
        """
        logger.debug("Updating record %s in table %s, fields: %s", record_id, table_id, sorted(data))
        with _confirmed_write():
            resp = self.session.patch(self._records_url(table_id), headers=self.headers, json={"Id": record_id, **data})
            logger.debug("Update row response: %s %s", resp.status_code, resp.text[:200])
            resp.raise_for_status()
            return resp.json()

    def upload_file(
        self,
        table_id: str,
        record_id: int,
        field_id: str,
        file_data: bytes,
        filename: str,
        mime_type: str = "application/pdf",
        field_name: str | None = None,
    ) -> dict[str, Any]:
        """
        Upload a file to a NocoDB attachment field using a two-step process:
        1. Upload file to NocoDB storage (v2 API) to get attachment metadata
        2. Update the record (v2 API) with the attachment metadata

        Fails without changing the record when its current attachments cannot be read,
        because writing only the new file would remove them.

        Args:
            table_id: Table ID
            record_id: Record ID
            field_id: Field ID (for fetching current attachments)
            file_data: Binary file data
            filename: Name of the file
            mime_type: MIME type
            field_name: Field name to use in PATCH (defaults to field_id if not provided)

        Reference: https://nocodb.com/docs/product-docs/developer-resources/rest-apis/upload-via-api
        """
        from io import BytesIO

        logger.debug(
            "Uploading file to table %s, record %s, field %s, filename %s",
            table_id,
            record_id,
            field_id,
            filename,
        )

        # Step 1: Upload file to NocoDB storage
        upload_url = f"{self.api_root}/api/v2/storage/upload"

        files = {"file": (filename, BytesIO(file_data), mime_type)}

        logger.debug("Uploading file to NocoDB storage: %s", upload_url)
        resp = self.session.post(upload_url, headers=self.headers, files=files)
        logger.debug("Upload file response: %s %s", resp.status_code, resp.text[:500])
        resp.raise_for_status()
        upload_result = resp.json()
        logger.debug("Upload file result: %s", upload_result)

        # Step 2: Update the record with the attachment metadata, keeping the attachments it already has
        update_field = field_name or field_id
        row = self.get_row(table_id, str(record_id))
        if update_field not in row:
            raise ValueError(f"NocoDB omitted attachment field {update_field}")
        current_attachments = row[update_field]
        if current_attachments is None:
            current_attachments = []
        elif not isinstance(current_attachments, list):
            raise ValueError(f"Invalid attachment list for {update_field}")
        new_attachments = upload_result if isinstance(upload_result, list) else [upload_result]

        return self.update_row(table_id, record_id, {update_field: current_attachments + new_attachments})

    def link_records(
        self,
        table_id: str,
        record_id: int,
        field_id: str,
        linked_record_ids: list[int],
    ) -> dict[str, Any]:
        """
        Link records in a many-to-many relationship via NocoDB v2 API.

        Uses POST /api/v2/tables/{tableId}/links/{linkFieldId}/records/{recordId}

        Args:
            table_id: The source table ID
            record_id: The ID of the record in the source table
            field_id: The link field ID
            linked_record_ids: List of IDs to link from the target table

        Returns:
            API response

        Raises:
            requests.HTTPError: NocoDB refused the change.
            WriteOutcomeUnknownError: the change may or may not have been saved.
        """
        logger.debug(
            "Linking records in table %s, record %s, field %s, linked IDs: %s",
            table_id,
            record_id,
            field_id,
            linked_record_ids,
        )

        url = f"{self.api_root}/api/v2/tables/{table_id}/links/{field_id}/records/{record_id}"

        # Payload is an array of record IDs with capital "Id" per v2 API
        data = [{"Id": link_id} for link_id in linked_record_ids]

        logger.debug("Linking records via v2 API: %s with data: %s", url, data)
        with _confirmed_write():
            resp = self.session.post(url, headers=self.headers, json=data)
            logger.debug("Link records response: %s %s", resp.status_code, resp.text[:400])
            resp.raise_for_status()
            result = resp.json()
        logger.debug("Link records result: %s", result)
        return result

    def list_jurisdictions(
        self,
        jurisdiction_value: str,
    ) -> list[int]:
        """
        Resolve jurisdiction IDs from various input formats (ID, ISO3 code, or Name).

        Args:
            jurisdiction_value: Can be an ID, ISO3 code (Alpha_3_Code), or Name

        Returns:
            List of jurisdiction IDs
        """
        if not jurisdiction_value or not jurisdiction_value.strip():
            return []

        # Try as numeric ID first
        try:
            jur_id = int(jurisdiction_value.strip())
            # Verify it exists by fetching jurisdictions
            rows = self.list_rows(JURISDICTIONS_TABLE_ID, limit=1000)
            for row in rows:
                row_id = row.get("id") or row.get("Id")
                if row_id and int(row_id) == jur_id:
                    return [jur_id]
            # ID not found
            logger.warning("Jurisdiction ID %d not found", jur_id)
            return []
        except ValueError:
            pass

        # Search by Alpha_3_Code or Name
        # Note: This is a simplified implementation
        # In production, you'd want to use proper NocoDB filtering
        rows = self.list_rows(JURISDICTIONS_TABLE_ID, limit=1000)

        search_value = jurisdiction_value.strip().lower()
        for row in rows:
            alpha3 = row.get("Alpha-3 Code") or row.get("Alpha_3_Code", "")
            name = row.get("Name", "")

            if (alpha3 and alpha3.lower() == search_value) or (name and name.lower() == search_value):
                row_id = row.get("id") or row.get("Id")
                if row_id:
                    return [int(row_id)]

        logger.warning("Could not find jurisdiction for value: %s", jurisdiction_value)
        return []
