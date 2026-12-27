"""Normalization and CoLD insertion steps for approving suggestions, used by the moderation service."""

import hashlib
import json
import logging
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from app.case_analyzer.steps import AnalysisStep, persisted_key
from app.case_analyzer.utils.legal_system import requires_common_law_steps
from app.case_analyzer.validation import is_placeholder_text
from app.services.azure_storage import download_blob_with_managed_identity
from app.services.moderation_writer import MainDBWriter
from app.services.nocodb import (
    COURT_DECISIONS_JURISDICTIONS_FIELD_ID,
    COURT_DECISIONS_PDF_FIELD_ID,
    COURT_DECISIONS_TABLE_ID,
    NocoDBService,
    WriteOutcomeUnknownError,
)
from app.services.suggestions import SuggestionService

logger = logging.getLogger(__name__)

COURTS_POSITION_FIELD = "Court's Position"
OBITER_DICTA_FIELD = f"{COURTS_POSITION_FIELD} (Obiter Dicta)"
DISSENTING_OPINIONS_FIELD = f"{COURTS_POSITION_FIELD} (Dissenting Opinions)"
JURISDICTIONS_FIELD = "Jurisdictions"
PDF_FIELD = "Official Source (PDF)"

OPINION_LABELS = {OBITER_DICTA_FIELD: "Obiter Dicta", DISSENTING_OPINIONS_FIELD: "Dissenting Opinions"}
"""Parts of an analysis that a moderator chooses separately -> how each is introduced within the Court's Position."""

NOCO_API_FIELD_TITLES = {
    "Case_Citation": "Case Citation",
    "Choice_of_Law_Issue": "Choice of Law Issue",
    "Court_s_Position": COURTS_POSITION_FIELD,
    "Date_of_Judgment": "Date of Judgment",
    "Internal_Notes": "Internal Notes",
    "PIL_Provisions": "PIL Provisions",
    "Relevant_Facts": "Relevant Facts",
    "obiter_dicta": OBITER_DICTA_FIELD,
    "dissenting_opinions": DISSENTING_OPINIONS_FIELD,
}

DECISION_DATE_KEYS = (
    "decision_date_edited",
    "date_of_judgment_edited",
    "date_edited",
    "decision_date",
    "date_of_judgment",
    "date",
)

ANALYZER_STEP_FIELDS: dict[str, tuple[AnalysisStep, str, str]] = {
    "case_citation": (AnalysisStep.CASE_CITATION, "case_citation", ", "),
    "choice_of_law_sections": (AnalysisStep.COL_EXTRACTION, "col_sections", "\n\n"),
    "themes": (AnalysisStep.THEME_CLASSIFICATION, "themes", ", "),
    "abstract": (AnalysisStep.ABSTRACT, "abstract", "\n\n"),
    "relevant_facts": (AnalysisStep.RELEVANT_FACTS, "relevant_facts", "\n\n"),
    "legal_provisions": (AnalysisStep.PIL_PROVISIONS, "pil_provisions", ", "),
    "choice_of_law_issue": (AnalysisStep.COL_ISSUE, "col_issue", "\n\n"),
    "courts_position": (AnalysisStep.COURTS_POSITION, "courts_position", "\n\n"),
    "obiter_dicta": (AnalysisStep.OBITER_DICTA, "obiter_dicta", "\n\n"),
    "dissenting_opinions": (AnalysisStep.DISSENTING_OPINIONS, "dissenting_opinions", "\n\n"),
}
"""Submission field -> the analysis step that produces it, its key in that step's result, and the list separator."""


class StructuredDataError(ValueError):
    """Raised when a field of an analysis holds structured data, which would be published as JSON."""

    def __init__(self, field: str) -> None:
        super().__init__(f"{field.replace('_', ' ').capitalize()} holds structured data instead of text")


def plain_text(field: str, value: Any, separator: str = ", ") -> Any:
    """Return the value of a field as it may be published: lists of texts joined, other plain values unchanged.

    Raises:
        StructuredDataError: the value is structured data.
    """
    if isinstance(value, list):
        return separator.join(str(plain_text(field, entry)).strip() for entry in value if entry not in (None, "")) or None
    if isinstance(value, dict):
        raise StructuredDataError(field)
    return value


def is_analyzer_step_results(payload: Any) -> bool:
    """Check if payload holds the analyzer's own step results, as it does until the analysis is submitted."""
    if not isinstance(payload, dict) or "data" in payload or any(key.endswith("_edited") for key in payload):
        return False
    return any(isinstance(payload.get(step), dict) for step, _, _ in ANALYZER_STEP_FIELDS.values())


def submitted_data_from_steps(steps: dict[str, Any]) -> dict[str, Any]:
    """Return analyzer step results in the submitted_data format, without their reasoning and evidence.

    Placeholders such as "NA" are left out: they mean the decision has no such content.

    Raises:
        StructuredDataError: a step result does not have the expected key.
    """
    submitted: dict[str, Any] = {}
    for field, (step, key, separator) in ANALYZER_STEP_FIELDS.items():
        result = steps.get(step)
        text = plain_text(field, result.get(key, result) if isinstance(result, dict) else result, separator)
        if text is not None and not is_placeholder_text(str(text)):
            submitted[field] = text

    jurisdiction = steps.get(persisted_key(AnalysisStep.JURISDICTION_DETECTION))
    if isinstance(jurisdiction, dict):
        name = jurisdiction.get("precise_jurisdiction")
        if name and not is_placeholder_text(name):
            submitted["jurisdiction"] = name
        submitted["raw_data"] = {"jurisdiction": {**jurisdiction, "precise_jurisdiction": submitted.get("jurisdiction")}}
    return submitted


def norm_key_map(d: dict[str, Any]) -> dict[str, Any]:
    """Return a case- and punctuation-insensitive key map for convenient lookup."""

    def norm(s: str) -> str:
        return "".join(ch.lower() for ch in s if ch.isalnum())

    return {norm(k): v for k, v in d.items()}


def first_match(d: dict[str, Any], *keys: str) -> Any:
    """Get first matching value from dict using normalized key lookup."""
    if not d:
        return None
    km = norm_key_map(d)
    for k in keys:
        nk = "".join(ch.lower() for ch in k if ch.isalnum())
        if nk in km:
            return km[nk]
    return None


def find_decision_date(fields: dict[str, Any]) -> Any:
    """Return the submitted decision date, edited values first, or None when every date field is blank.

    The submission time is never a substitute: it would be published as the date of the court decision.
    """
    for key in DECISION_DATE_KEYS:
        value = first_match(fields, key)
        if value is not None and str(value).strip():
            return value
    return None


def is_new_submitted_data_format(payload: Any) -> bool:
    """Check if payload is in new submitted_data format (flat keys, no nested 'data')."""
    if not isinstance(payload, dict):
        return False
    return ("abstract" in payload or "courts_position" in payload or "legal_provisions" in payload) and "data" not in payload


def merge_opinions(values: dict[str, Any]) -> dict[str, Any]:
    """Return the fields as NocoDB stores them: obiter dicta and dissenting opinions within the Court's Position."""
    opinions = [f"{label}: {str(values[title]).strip()}" for title, label in OPINION_LABELS.items() if values.get(title)]
    merged = {title: value for title, value in values.items() if title not in OPINION_LABELS}
    if opinions:
        position = str(values.get(COURTS_POSITION_FIELD) or "").strip()
        merged[COURTS_POSITION_FIELD] = "\n\n".join([position, *opinions] if position else opinions)
    return merged


def split_opinions(position: str | None) -> dict[str, str]:
    """Undo `merge_opinions`: return the parts a stored Court's Position has, by the fields a moderator chooses from.

    An opinion starts at a line with its label and ends at the next label. Opinions with the same label are one part.
    """
    titles = {label: title for title, label in OPINION_LABELS.items()}
    main, *labelled = re.split(f"^({'|'.join(titles)}):", position or "", flags=re.MULTILINE)
    parts = {COURTS_POSITION_FIELD: main.strip()}
    for label, text in zip(labelled[::2], labelled[1::2], strict=True):
        title = titles[label]
        parts[title] = "\n\n".join(filter(None, [parts.get(title), text.strip()]))
    return {title: text for title, text in parts.items() if text}


def normalize_submitted_data(submitted_data: dict[str, Any], item: dict[str, Any]) -> dict[str, Any]:
    """Normalize the new submitted_data format for display and NocoDB submission.

    The new format has flat keys like 'jurisdiction', 'abstract', 'legal_provisions'
    directly at the top level, with a 'raw_data' JSON string containing original
    analysis results and jurisdiction info.

    A submission that records its edited fields leaves out those the submitter cleared, so only
    submissions without that record fall back to the analyzer's own sections and themes.

    Args:
        submitted_data: The submitted_data from the case_analyzer record
        item: The full database row with metadata (username, user_email, data, etc.)

    Returns:
        Normalized dict with standardized field names for display/submission
    """
    result: dict[str, Any] = {}

    # Top-level meta from item
    result["username"] = item.get("username") or submitted_data.get("username")
    result["user_email"] = item.get("user_email") or submitted_data.get("user_email")
    result["model"] = item.get("model") or submitted_data.get("model")
    result["case_citation"] = submitted_data.get("case_citation") or item.get("case_citation")

    # Parse raw_data if available for additional context
    raw_data_parsed: dict[str, Any] = {}
    if submitted_data.get("raw_data"):
        try:
            raw_str = submitted_data["raw_data"]
            raw_data_parsed = json.loads(raw_str) if isinstance(raw_str, str) else raw_str
        except ValueError:
            logger.warning("Ignoring malformed raw_data on case analyzer record %s", item.get("id"))

    # Get jurisdiction info from raw_data.jurisdiction if available
    jurisdiction_info = raw_data_parsed.get("jurisdiction", {}) or {}

    result["date"] = find_decision_date(submitted_data)

    # Jurisdiction (precise) - in new format, 'jurisdiction' field IS the precise jurisdiction
    # Fall back to raw_data.jurisdiction or item's analyzer.jurisdiction.result data
    result["jurisdiction"] = submitted_data.get("jurisdiction") or jurisdiction_info.get("precise_jurisdiction")

    # Additional fallback: get from analyzer column if available
    if not result["jurisdiction"]:
        analyzer_data = item.get("analyzer", {})
        if isinstance(analyzer_data, str):
            try:
                analyzer_data = json.loads(analyzer_data)
            except TypeError, ValueError:
                analyzer_data = {}
        if isinstance(analyzer_data, dict):
            jur_step = analyzer_data.get("jurisdiction", {})
            if isinstance(jur_step, dict):
                jur_result = jur_step.get("result", {})
                if isinstance(jur_result, dict):
                    result["jurisdiction"] = jur_result.get("precise_jurisdiction")

    # Jurisdiction Type (law family) - from raw_data.jurisdiction
    jurisdiction_type = jurisdiction_info.get("legal_system_type")
    result["jurisdiction_type"] = jurisdiction_type

    analysis_results = {} if "editedFields" in raw_data_parsed else raw_data_parsed.get("analysisResults") or {}
    col_extraction = analysis_results.get("col_extraction") or {}
    result["choice_of_law_sections"] = plain_text(
        "choice_of_law_sections",
        submitted_data.get("choice_of_law_sections") or col_extraction.get("col_section") or col_extraction.get("col_sections"),
        "\n\n",
    )
    theme_classification = analysis_results.get("theme_classification") or {}
    result["theme"] = (
        submitted_data.get("themes")
        or theme_classification.get("classification")
        or theme_classification.get("theme")
        or theme_classification.get("themes")
    )

    # Direct fields from new format
    result["abstract"] = submitted_data.get("abstract")
    result["relevant_facts"] = submitted_data.get("relevant_facts")
    result["pil_provisions"] = submitted_data.get("legal_provisions")  # New format uses 'legal_provisions'
    result["choice_of_law_issue"] = submitted_data.get("choice_of_law_issue")

    result["courts_position"] = submitted_data.get("courts_position")
    is_common_law = "common" in (jurisdiction_type or "").lower()
    if is_common_law or requires_common_law_steps(jurisdiction_type, result["jurisdiction"]):
        result["obiter_dicta"] = submitted_data.get("obiter_dicta")
        result["dissenting_opinions"] = submitted_data.get("dissenting_opinions")

    # Preserve raw data
    result["raw_data"] = submitted_data.get("raw_data")

    # pdf_url and file_name from the data column (not submitted_data)
    # These are stored in the original data column during upload
    legacy_data: dict[str, Any] = {}
    item_data = item.get("data")
    if isinstance(item_data, dict):
        legacy_data = item_data
    elif isinstance(item_data, str):
        try:
            parsed = json.loads(item_data)
            if isinstance(parsed, dict):
                legacy_data = parsed
        except ValueError:
            logger.warning("Ignoring malformed data column on case analyzer record %s", item.get("id"))
    result["pdf_url"] = legacy_data.get("pdf_url") or submitted_data.get("pdf_url")
    result["file_name"] = legacy_data.get("file_name") or submitted_data.get("file_name")

    return result


def normalize_case_analyzer_payload(raw: Any, item: dict[str, Any]) -> dict[str, Any]:
    """Flatten and normalize the analyzer payload for read-only display.

    Supports two formats:
    1. NEW format (submitted_data): flat keys - delegates to normalize_submitted_data
    2. OLD format (legacy data): nested 'data' object with '_edited' suffix fields

    Rules for old format:
    - Prefer *_edited fields.
    - Jurisdiction -> precise_jurisdiction(_edited)
    - Jurisdiction Type -> jurisdiction(_edited)
    - Choice of Law Section(s) -> last item of col_section(_edited)
    - Theme -> last item of classification(_edited)
    - Obiter dicta and dissenting opinions are kept for common law only
    """
    if not isinstance(raw, dict):
        raw = {}

    # Detect and delegate to new format handler
    if is_new_submitted_data_format(raw):
        return normalize_submitted_data(raw, item)

    # OLD FORMAT: nested 'data' object with '_edited' suffix fields
    result: dict[str, Any] = {}

    # Top-level meta from item (always available)
    result["username"] = item.get("username") or raw.get("username")
    result["user_email"] = item.get("user_email") or raw.get("user_email")
    result["model"] = item.get("model") or raw.get("model")
    # Load inner data
    data_obj: Any = raw.get("data") if "data" in raw else raw
    if isinstance(data_obj, str):
        try:
            data_obj = json.loads(data_obj)
        except ValueError:
            logger.warning("Ignoring malformed nested data on case analyzer record %s", item.get("id"))
    if not isinstance(data_obj, dict):
        data_obj = {}

    result["case_citation"] = (
        first_match(data_obj, "case_citation_edited") or item.get("case_citation") or raw.get("case_citation")
    )

    # Helpers
    def pref(*names: str) -> Any:
        edited_first: list[str] = []
        plain: list[str] = []
        for n in names:
            (edited_first if n.endswith("_edited") else plain).append(n)
        keys: list[str] = []
        keys.extend(edited_first)
        keys.extend(plain)
        return first_match(data_obj, *keys)

    def last_item(val: Any) -> Any:
        if isinstance(val, list):
            # choose last non-empty item
            for x in reversed(val):
                if x is None:
                    continue
                s = str(x).strip()
                if s:
                    return x
            return None
        return val

    result["date"] = find_decision_date(data_obj)

    # Jurisdiction (precise)
    result["jurisdiction"] = pref("precise_jurisdiction_edited", "precise_jurisdiction")

    # Jurisdiction Type (law family)
    jurisdiction_type = pref("jurisdiction_edited", "jurisdiction")
    result["jurisdiction_type"] = jurisdiction_type

    # Sections and themes
    result["choice_of_law_sections"] = last_item(pref("col_section_edited", "col_section"))
    result["theme"] = last_item(pref("classification_edited", "classification"))

    # Abstract and facts
    result["abstract"] = pref("abstract_edited", "abstract", "summary_edited", "summary")
    result["relevant_facts"] = pref("relevant_facts_edited", "relevant_facts", "facts_edited", "facts")

    # PIL/CoL
    result["pil_provisions"] = pref("pil_provisions_edited", "pil_provisions")
    result["choice_of_law_issue"] = pref(
        "choice_of_law_issue_edited",
        "choice_of_law_issue",
        "col_issue_edited",
        "col_issue",
    )

    # Determine common vs civil law, which decides whether opinions are kept
    is_common_law_raw = pref("is_common_law_edited", "is_common_law", "common_law_edited", "common_law")
    is_common_law: bool | None = None
    if isinstance(is_common_law_raw, bool):
        is_common_law = is_common_law_raw
    elif isinstance(is_common_law_raw, str):
        is_common_law = is_common_law_raw.strip().lower() in {
            "true",
            "1",
            "yes",
            "y",
            "common",
            "common law",
        }
    # If still unknown, infer from jurisdiction_type string
    if is_common_law is None and isinstance(jurisdiction_type, str):
        jt = jurisdiction_type.strip().lower()
        if "common" in jt:
            is_common_law = True
        elif "civil" in jt:
            is_common_law = False

    result["courts_position"] = pref("courts_position_edited", "courts_position")
    if is_common_law is True or requires_common_law_steps(None, result["jurisdiction"]):
        result["obiter_dicta"] = pref("obiter_dicta_edited", "obiter_dicta")
        result["dissenting_opinions"] = pref("dissenting_opinions_edited", "dissenting_opinions")

    # Preserve raw analyzer output for copy/paste
    try:
        result["raw_data"] = json.dumps(data_obj, ensure_ascii=False, indent=2)
    except TypeError, ValueError:
        result["raw_data"] = str(data_obj)

    # Preserve pdf_url and file_name for approval workflow
    result["pdf_url"] = data_obj.get("pdf_url") or raw.get("pdf_url")
    result["file_name"] = data_obj.get("file_name") or raw.get("file_name")

    return result


def resolve_jurisdiction_ids(
    nocodb_service: NocoDBService,
    court_decision_data: dict[str, Any],
) -> list[int]:
    """Resolve jurisdiction string to NocoDB jurisdiction IDs."""
    jurisdiction_ids: list[int] = []
    jurisdiction_value = court_decision_data.get("jurisdiction")
    if jurisdiction_value:
        try:
            jurisdiction_ids = nocodb_service.list_jurisdictions(str(jurisdiction_value))

            if not jurisdiction_ids:
                logger.warning(
                    "Could not resolve jurisdiction '%s' - record will be created without jurisdiction link",
                    jurisdiction_value,
                )
        except Exception as e:
            logger.warning(
                "Failed to resolve jurisdiction '%s': %s - record will be created without jurisdiction link",
                jurisdiction_value,
                str(e),
                exc_info=True,
            )
    return jurisdiction_ids


def prepare_nocodb_data(
    writer: MainDBWriter,
    court_decision_data: dict[str, Any],
) -> dict[str, Any]:
    """Name the values by the fields a moderator chooses from; `merge_opinions` turns them into NocoDB's own."""
    column_mapping = writer.COLUMN_MAPPINGS.get("Court_Decisions", {})
    nocodb_data: dict[str, Any] = {}

    for key, value in court_decision_data.items():
        if key == "jurisdiction":
            # Skip jurisdiction - handled separately via link_records
            continue
        physical_column = column_mapping.get(key, key)
        nocodb_column = NOCO_API_FIELD_TITLES.get(physical_column, physical_column)
        if value is not None and value != "":
            nocodb_data[nocodb_column] = value

    return nocodb_data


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


def pdf_file_name(pdf_url: str, file_name: str | None) -> str:
    """Return the name a submitted PDF was uploaded with, or else its name in storage, always ending in .pdf."""
    name = file_name or PurePosixPath(urlparse(pdf_url).path).name or "document"
    return name if name.lower().endswith(".pdf") else f"{name}.pdf"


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


def normalize_for_approval(item: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """Return the normalized analysis of a case analyzer row, and whether it came from the legacy data column.

    Uses the submitted_data column if available (new records), then the analyzer's step results of an
    analysis that was never submitted, otherwise the legacy payload.

    Raises:
        StructuredDataError: a field holds structured data that cannot be published as text.
    """
    submitted_data = item.get("submitted_data")
    payload = item.get("payload") or {}
    is_legacy = False
    if submitted_data:
        normalized = normalize_submitted_data(submitted_data, item)
    elif is_analyzer_step_results(payload):
        normalized = normalize_submitted_data(submitted_data_from_steps(payload), item)
    else:
        normalized = normalize_case_analyzer_payload(payload, item)
        is_legacy = True
    return {key: value if key == "raw_data" else plain_text(key, value) for key, value in normalized.items()}, is_legacy


def submitted_pdf(item: dict[str, Any]) -> tuple[Any, Any]:
    """Return the URL and file name of the analyzed PDF, from the data column or else the payload."""
    legacy_data = item.get("data", {})
    if isinstance(legacy_data, str):
        try:
            legacy_data = json.loads(legacy_data)
        except TypeError, ValueError:
            legacy_data = {}
    if not isinstance(legacy_data, dict):
        legacy_data = {}
    payload: dict[str, Any] = item.get("payload") or {}
    return (
        legacy_data.get("pdf_url") or payload.get("pdf_url"),
        legacy_data.get("file_name") or payload.get("file_name"),
    )


class AnalysisChangedError(Exception):
    """Raised when an analysis no longer matches what the moderator reviewed."""

    def __init__(self) -> None:
        super().__init__("The analysis has changed since you opened it")


@dataclass(frozen=True)
class FieldSelection:
    """The fields a moderator chose to publish, and the `version` of the proposal they chose from."""

    fields: Sequence[str]
    version: str


@dataclass(frozen=True)
class NewCourtDecision:
    """The court decision a case analysis would create, by the fields a moderator chooses from."""

    values: dict[str, Any]
    jurisdiction: Any = None
    pdf_url: Any = None
    file_name: Any = None

    @property
    def fields(self) -> dict[str, str]:
        """Every field the decision would get, as text to review."""
        fields = {title: str(value) for title, value in self.values.items()}
        if self.jurisdiction:
            fields[JURISDICTIONS_FIELD] = str(self.jurisdiction)
        if self.pdf_url:
            fields[PDF_FIELD] = str(self.file_name or "Submitted PDF")
        return fields

    @property
    def version(self) -> str:
        """Identify the content, so that a later edit of the analysis is not published unreviewed."""
        return hashlib.sha256(json.dumps([self.fields, self.pdf_url], sort_keys=True).encode()).hexdigest()

    def select(self, selection: FieldSelection) -> NewCourtDecision:
        """Return the decision with only the chosen fields.

        Raises:
            AnalysisChangedError: the content is not the one the moderator chose from, or lacks a chosen field.
        """
        chosen = set(selection.fields)
        if selection.version != self.version or not chosen or not chosen <= self.fields.keys():
            raise AnalysisChangedError
        return replace(
            self,
            values={title: value for title, value in self.values.items() if title in chosen},
            jurisdiction=self.jurisdiction if JURISDICTIONS_FIELD in chosen else None,
            pdf_url=self.pdf_url if PDF_FIELD in chosen else None,
        )


def propose_court_decision(writer: MainDBWriter, item: dict[str, Any], normalized: dict[str, Any]) -> NewCourtDecision:
    """Return the court decision that approving a normalized case analysis would create."""
    data = writer.prepare_case_analyzer_for_court_decisions(normalized)
    pdf_url, file_name = submitted_pdf(item)
    return NewCourtDecision(prepare_nocodb_data(writer, data), data.get("jurisdiction"), pdf_url, file_name)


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
    suggestion_service: SuggestionService,
    writer: MainDBWriter,
    nocodb_service: NocoDBService,
    item: dict[str, Any],
    *,
    session: Session,
    selection: FieldSelection | None = None,
) -> CreatedCourtDecision:
    """Insert a case analysis into Court_Decisions via the NocoDB API.

    Publishes only the fields in `selection`, or every field without one. The normalized legacy
    payload is stored back through `session`, which must be the session holding the moderation
    lock on the suggestion row. A jurisdiction or PDF whose addition is not confirmed is reported
    in `unsaved_fields`, because the record itself is already saved.

    Raises:
        AnalysisChangedError: the analysis is not the one `selection` was made from.
    """
    normalized, is_legacy = normalize_for_approval(item)
    if is_legacy:
        suggestion_service.update_payload("case_analyzer", item["id"], {"normalized": normalized}, session=session)

    decision = propose_court_decision(writer, item, normalized)
    if selection is not None:
        decision = decision.select(selection)

    jurisdiction_ids = resolve_jurisdiction_ids(nocodb_service, {"jurisdiction": decision.jurisdiction})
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
