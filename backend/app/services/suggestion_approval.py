"""Writes approved suggestions to CoLD, used by the moderation service."""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.services.azure_storage import download_blob_with_managed_identity
from app.services.case_analysis_store import LockedAnalysis
from app.services.nocodb import (
    COURT_DECISIONS_JURISDICTIONS_FIELD_ID,
    COURT_DECISIONS_PDF_FIELD_ID,
    COURT_DECISIONS_TABLE_ID,
    NocoDBService,
    WriteOutcomeUnknownError,
)
from app.services.proposed_court_decision import (
    JURISDICTIONS_FIELD,
    PDF_FIELD,
    FieldSelection,
    merge_opinions,
    pdf_file_name,
    propose_court_decision,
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


@dataclass(frozen=True)
class CreatedCourtDecision:
    """A new court decision, and the published fields that may be missing from it."""

    record_id: int
    unsaved_fields: list[str]


def _added_to_new_record(merged_id: int | str, add: Callable[[], bool]) -> bool:
    """Return whether an addition to a record just created is confirmed.

    An unknown outcome counts as unconfirmed, not as an error: failing the approval would create the record again.
    """
    try:
        return add()
    except WriteOutcomeUnknownError:
        logger.exception("Could not confirm an addition to new court decision %s", merged_id)
        return False


def approve_case_analyzer(
    analysis: LockedAnalysis,
    nocodb_service: NocoDBService,
    *,
    selection: FieldSelection | None = None,
) -> CreatedCourtDecision:
    """Insert a case analysis into Court_Decisions via the NocoDB API.

    Publishes only the fields in `selection`, or every field without one. A jurisdiction or PDF whose
    addition is not confirmed is reported in `unsaved_fields`, because the record itself is already saved.

    Raises:
        StructuredDataError: a field holds structured data that cannot be published as text.
        AnalysisChangedError: the analysis is not the one `selection` was made from.
    """
    decision = propose_court_decision(analysis.item)
    if selection is not None:
        decision = decision.select(selection)

    jurisdiction_ids = resolve_jurisdiction_ids(nocodb_service, decision.jurisdiction)
    created_record = nocodb_service.create_row(COURT_DECISIONS_TABLE_ID, merge_opinions(decision.values))
    merged_id = created_record.get("id") or created_record.get("Id")

    if not merged_id:
        logger.error("Failed to get record ID from NocoDB response: %s", created_record)
        raise ValueError("Failed to create record in NocoDB")

    unsaved: list[str] = []
    if decision.jurisdiction and not _added_to_new_record(
        merged_id, lambda: link_jurisdictions(nocodb_service, jurisdiction_ids, merged_id)
    ):
        unsaved.append(JURISDICTIONS_FIELD)
    if decision.pdf_url and not _added_to_new_record(
        merged_id, lambda: handle_pdf_upload(nocodb_service, decision.pdf_url, decision.file_name, merged_id)
    ):
        unsaved.append(PDF_FIELD)

    return CreatedCourtDecision(int(merged_id), unsaved)
