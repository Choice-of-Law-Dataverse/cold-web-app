"""Writes approved suggestions to CoLD, used by the moderation service."""

import logging
from collections.abc import Callable
from typing import Any

import requests

from app.services.azure_storage import download_blob_with_managed_identity
from app.services.moderation_writer import SavedRecord
from app.services.nocodb import (
    COURT_DECISIONS_JURISDICTIONS_FIELD_ID,
    COURT_DECISIONS_PDF_FIELD_ID,
    COURT_DECISIONS_TABLE_ID,
    NocoDBService,
    WriteOutcomeUnknownError,
)
from app.services.proposed_court_decision import (
    DATE_FIELD,
    INTERNAL_NOTES_FIELD,
    JUDGMENT_DATE_FIELD,
    JURISDICTIONS_FIELD,
    PDF_FIELD,
    ProposedCourtDecision,
    merge_opinions,
    pdf_file_name,
)

logger = logging.getLogger(__name__)


def resolve_jurisdiction_ids(nocodb_service: NocoDBService, jurisdiction: str | None) -> list[int]:
    """Return the NocoDB ids of a jurisdiction, or none when it is unknown or cannot be looked up."""
    if not jurisdiction:
        return []
    try:
        jurisdiction_ids = nocodb_service.list_jurisdictions(jurisdiction)
    except Exception as e:
        logger.warning("Failed to resolve jurisdiction '%s': %s", jurisdiction, str(e), exc_info=True)
        return []
    if not jurisdiction_ids:
        logger.warning("Could not resolve jurisdiction '%s'", jurisdiction)
    return jurisdiction_ids


def link_jurisdictions(
    nocodb_service: NocoDBService,
    jurisdiction_ids: list[int],
    merged_id: int | str,
) -> bool:
    """Link jurisdiction IDs to the court decision record and return whether a link was made.

    A refused link is logged, not raised, because the record itself is already saved.

    Raises:
        WriteOutcomeUnknownError: the link may or may not have been saved.
    """
    if not jurisdiction_ids:
        return False
    try:
        nocodb_service.link_records(
            table_id=COURT_DECISIONS_TABLE_ID,
            record_id=int(merged_id),
            field_id=COURT_DECISIONS_JURISDICTIONS_FIELD_ID,
            linked_record_ids=jurisdiction_ids,
        )
    except WriteOutcomeUnknownError:
        raise
    except Exception as e:
        logger.exception("Failed to link jurisdictions: %s", str(e))
        return False
    return True


def handle_pdf_upload(
    nocodb_service: NocoDBService,
    pdf_url: Any,
    file_name: str | None,
    merged_id: int | str,
) -> bool:
    """Copy the submitted PDF from Azure to the court decision and return whether it was attached.

    A failed copy is logged, not raised, because the record itself is already saved.

    Raises:
        WriteOutcomeUnknownError: the PDF may or may not have been attached.
    """
    if not pdf_url or not isinstance(pdf_url, str) or not pdf_url.strip():
        logger.warning("No pdf_url found for record %s - skipping PDF upload", merged_id)
        return False

    try:
        pdf_data = download_blob_with_managed_identity(pdf_url)

        nocodb_service.upload_file(
            table_id=COURT_DECISIONS_TABLE_ID,
            record_id=int(merged_id),
            field_id=COURT_DECISIONS_PDF_FIELD_ID,
            file_data=pdf_data,
            filename=pdf_file_name(pdf_url, file_name),
            mime_type="application/pdf",
            field_name=PDF_FIELD,
        )
    except WriteOutcomeUnknownError:
        raise
    except Exception as e:
        logger.exception("Failed to download/upload PDF from %s: %s", pdf_url, str(e))
        return False
    return True


def normalize_domestic_instruments(updated_fields: dict[str, Any]) -> None:
    """Auto-derive year text for Domestic Instruments if missing."""
    if (not updated_fields.get("date_year_of_entry_into_force")) and updated_fields.get("entry_into_force"):
        updated_fields["date_year_of_entry_into_force"] = str(updated_fields["entry_into_force"])[:4]


def _added_to_new_record(merged_id: int | str, add: Callable[[], bool]) -> bool:
    """Return whether an addition to a record just created is confirmed.

    An unknown outcome counts as unconfirmed, not as an error: failing the approval would create the record again.
    """
    try:
        return add()
    except WriteOutcomeUnknownError:
        logger.exception("Could not confirm an addition to new court decision %s", merged_id)
        return False


def insert_court_decision(nocodb: NocoDBService, decision: ProposedCourtDecision) -> int:
    """Return the new record ID. An unreadable receipt does not mean that the insert failed."""
    row = nocodb.create_row(COURT_DECISIONS_TABLE_ID, merge_opinions(decision.values))
    record_id = str(row.get("id") or row.get("Id"))
    if not record_id.isascii() or not record_id.isdigit() or int(record_id) <= 0:
        raise WriteOutcomeUnknownError("NocoDB did not confirm the new court decision's record ID")
    return int(record_id)


def holds_created_text(nocodb: NocoDBService, record_id: int, fields: dict[str, str]) -> bool:
    """Return whether a court decision holds text that an insert of `fields` would have saved.

    One matching text is enough, since the record may have been corrected since. Dates and internal
    notes can be the same in unrelated decisions, so they count only when nothing else was inserted.
    A record created without any text cannot be compared, and only has to exist.

    Raises:
        requests.RequestException: the record does not exist or could not be read.
    """
    inserted = merge_opinions({title: text for title, text in fields.items() if title not in (JURISDICTIONS_FIELD, PDF_FIELD)})
    shared = (DATE_FIELD, JUDGMENT_DATE_FIELD, INTERNAL_NOTES_FIELD)
    texts = {title: text for title, text in inserted.items() if title not in shared} or inserted
    row = nocodb.get_row(COURT_DECISIONS_TABLE_ID, str(record_id), ["Id", *texts])
    if str(row.get("Id") or row.get("id")) != str(record_id):
        return False
    return not texts or any(str(row.get(title) or "").split() == text.split() for title, text in texts.items())


def court_decision_exists(nocodb: NocoDBService, record_id: int) -> bool:
    """Return whether NocoDB has the court decision.

    Only its own "record not found" counts as absent: a proxy also answers 404 while NocoDB is stopped.

    Raises:
        requests.RequestException: NocoDB could not tell.
    """
    try:
        nocodb.get_row(COURT_DECISIONS_TABLE_ID, str(record_id), ["Id"])
    except requests.HTTPError as e:
        if e.response is not None and e.response.status_code == 404 and "RECORD_NOT_FOUND" in e.response.text:
            return False
        raise
    return True


def add_jurisdiction_and_pdf(nocodb_service: NocoDBService, decision: ProposedCourtDecision, merged_id: int) -> SavedRecord:
    """Report unconfirmed additions without retrying creation of the saved decision."""
    jurisdiction_ids = resolve_jurisdiction_ids(nocodb_service, decision.jurisdiction)
    unsaved: list[str] = []
    if decision.jurisdiction and not _added_to_new_record(
        merged_id, lambda: link_jurisdictions(nocodb_service, jurisdiction_ids, merged_id)
    ):
        unsaved.append(JURISDICTIONS_FIELD)
    if decision.pdf_url and not _added_to_new_record(
        merged_id, lambda: handle_pdf_upload(nocodb_service, decision.pdf_url, decision.file_name, merged_id)
    ):
        unsaved.append(PDF_FIELD)

    return SavedRecord(merged_id, unsaved)
