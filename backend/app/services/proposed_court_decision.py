"""Reads a stored case analysis as the court decision it proposes.

Analyses are stored in several formats: the text its author submitted, the analyzer's own step results,
and older payloads with separately edited fields. `propose_court_decision` is the only reader of all of
them, so what a moderator sees, compares, creates and updates is always the same.
"""

import hashlib
import json
import logging
import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import urlparse

from app.case_analyzer.steps import AnalysisStep, persisted_key
from app.case_analyzer.utils.legal_system import requires_common_law_steps
from app.case_analyzer.validation import is_placeholder_text

logger = logging.getLogger(__name__)

PUBLISHED_DATE_FORMAT = "%d.%m.%Y"

CITATION_FIELD = "Case Citation"
DATE_FIELD = "Date"
INTERNAL_NOTES_FIELD = "Internal Notes"
JUDGMENT_DATE_FIELD = "Date of Judgment"
COURTS_POSITION_FIELD = "Court's Position"
OBITER_DICTA_FIELD = f"{COURTS_POSITION_FIELD} (Obiter Dicta)"
DISSENTING_OPINIONS_FIELD = f"{COURTS_POSITION_FIELD} (Dissenting Opinions)"
JURISDICTIONS_FIELD = "Jurisdictions"
PDF_FIELD = "Official Source (PDF)"

OPINION_LABELS = {OBITER_DICTA_FIELD: "Obiter Dicta", DISSENTING_OPINIONS_FIELD: "Dissenting Opinions"}
"""Parts of an analysis that a moderator chooses separately -> how each is introduced within the Court's Position."""

TEXT_FIELDS = {
    "abstract": "Abstract",
    "relevant_facts": "Relevant Facts",
    "pil_provisions": "PIL Provisions",
    "choice_of_law_issue": "Choice of Law Issue",
    "courts_position": COURTS_POSITION_FIELD,
    "obiter_dicta": OBITER_DICTA_FIELD,
    "dissenting_opinions": DISSENTING_OPINIONS_FIELD,
    "choice_of_law_sections": "Quote",
}
"""Text of an analysis -> the field of a court decision it is published in, by its NocoDB title."""

INTERNAL_NOTE_LABELS = {
    "jurisdiction_type": "Jurisdiction Type",
    "theme": "Theme",
    "model": "AI Model",
}
"""Parts of an analysis without a field of their own -> how each is introduced within the internal notes."""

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
class ProposedCourtDecision:
    """The court decision a case analysis proposes, by the fields a moderator chooses from.

    `values` holds the text fields; `merge_opinions` turns them into the ones NocoDB stores. `identifier`
    is the bare case number the analyzer extracted, which the citation may no longer contain.
    """

    values: dict[str, str]
    jurisdiction: str | None = None
    pdf_url: Any = None
    file_name: Any = None
    identifier: str = ""

    @property
    def fields(self) -> dict[str, str]:
        """Every field the decision would get, as text to review."""
        fields = dict(self.values)
        if self.jurisdiction:
            fields[JURISDICTIONS_FIELD] = self.jurisdiction
        if self.pdf_url:
            fields[PDF_FIELD] = str(self.file_name or "").strip() or "Submitted PDF"
        return fields

    @property
    def version(self) -> str:
        """Identify the content, so that a later edit of the analysis is not published unreviewed."""
        return hashlib.sha256(json.dumps([self.fields, self.pdf_url], sort_keys=True).encode()).hexdigest()

    @property
    def search_text(self) -> str:
        """Return the text that finds the decision among the existing ones.

        This is the bare case number, since the full citation adds the court, date or parties in a form the
        stored record may not have. The citation replaces a number that its author took out of it.
        """
        citation = self.values.get(CITATION_FIELD, "")
        if re.search(r"\d", self.identifier) and self.identifier in citation:
            return self.identifier
        return citation

    def select(self, selection: FieldSelection) -> ProposedCourtDecision:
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


def propose_court_decision(item: dict[str, Any]) -> ProposedCourtDecision:
    """Return the court decision that a stored case analysis proposes, whatever format it is stored in.

    Reads the submitted text if there is any, then the step results of an analysis that was never
    submitted, otherwise the older payload.

    Raises:
        StructuredDataError: a field holds structured data that cannot be published as text.
    """
    submitted = item.get("submitted_data")
    payload = item.get("payload") or {}
    if submitted:
        analysis = _read_submission(submitted, item)
    elif _is_step_results(payload):
        analysis = _read_submission(_submission_from_steps(payload), item)
    elif _is_submission(payload):
        analysis = _read_submission(payload, item)
    else:
        analysis = _read_edited_payload(payload, item)
    texts = {key: str(_plain_text(key, value) or "").strip() for key, value in analysis.items()}

    pdf_url, file_name = submitted_pdf(item)
    return ProposedCourtDecision(
        values=_published_values(texts),
        jurisdiction=texts["jurisdiction"] or None,
        pdf_url=pdf_url,
        file_name=file_name,
        identifier=_extracted_identifier(submitted or payload),
    )


def submitted_pdf(item: dict[str, Any]) -> tuple[Any, Any]:
    """Return the URL of the PDF stored with the draft and its file name, which the payload may give instead."""
    stored = _json_object(item.get("data"))
    payload: dict[str, Any] = item.get("payload") or {}
    return stored.get("pdf_url"), stored.get("file_name") or payload.get("file_name")


def pdf_file_name(pdf_url: str, file_name: str | None) -> str:
    """Return the name a submitted PDF was uploaded with, or else its name in storage, always ending in .pdf."""
    name = file_name or PurePosixPath(urlparse(pdf_url).path).name or "document"
    return name if name.lower().endswith(".pdf") else f"{name}.pdf"


def parse_day(value: Any) -> date | None:
    """Return the day a date in the published or ISO format names, or None when it is not a full day."""
    text = str(value or "").strip()
    try:
        return date.strptime(text, PUBLISHED_DATE_FORMAT)
    except ValueError:
        pass
    try:
        return datetime.fromisoformat(text).date()
    except ValueError:
        return None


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


def _published_values(texts: dict[str, str]) -> dict[str, str]:
    """Return the text fields of the court decision, by NocoDB title and without the empty ones.

    The decision date is the date of judgment, a column that takes only full days. It also fills the general
    date, in the published format that search sorts by. Anything less than a full day, such as a year, fills
    only the general date.
    """
    day = parse_day(texts["date"])
    values = {
        CITATION_FIELD: texts["case_citation"],
        JUDGMENT_DATE_FIELD: day.isoformat() if day else "",
        DATE_FIELD: day.strftime(PUBLISHED_DATE_FORMAT) if day else texts["date"],
        **{title: texts.get(key, "") for key, title in TEXT_FIELDS.items()},
        INTERNAL_NOTES_FIELD: "\n".join(f"{label}: {texts[key]}" for key, label in INTERNAL_NOTE_LABELS.items() if texts[key]),
    }
    return {title: value for title, value in values.items() if value}


def _read_submission(submission: dict[str, Any], item: dict[str, Any]) -> dict[str, Any]:
    """Read the text an author submitted, with the analyzer's original results in `raw_data`.

    A submission that records its edited fields leaves out those the author cleared, so only
    submissions without that record fall back to the analyzer's own sections and themes.
    """
    snapshot = _json_object(submission.get("raw_data"))
    detected = _json_object(snapshot.get("jurisdiction"))
    results = {} if "editedFields" in snapshot else _json_object(snapshot.get("analysisResults"))
    extraction = _json_object(results.get("col_extraction"))
    classification = _json_object(results.get("theme_classification"))
    jurisdiction = submission.get("jurisdiction") or detected.get("precise_jurisdiction")
    jurisdiction_type = detected.get("legal_system_type")

    analysis = {
        "case_citation": submission.get("case_citation") or item.get("case_citation"),
        "date": _decision_date(submission),
        "jurisdiction": jurisdiction,
        "jurisdiction_type": jurisdiction_type,
        "model": item.get("model") or submission.get("model"),
        "theme": (
            submission.get("themes")
            or classification.get("classification")
            or classification.get("theme")
            or classification.get("themes")
        ),
        "abstract": submission.get("abstract"),
        "relevant_facts": submission.get("relevant_facts"),
        "pil_provisions": submission.get("legal_provisions"),
        "choice_of_law_issue": submission.get("choice_of_law_issue"),
        "choice_of_law_sections": _plain_text(
            "choice_of_law_sections",
            submission.get("choice_of_law_sections") or extraction.get("col_section") or extraction.get("col_sections"),
            "\n\n",
        ),
        "courts_position": submission.get("courts_position"),
    }
    if _keeps_opinions(jurisdiction, jurisdiction_type):
        analysis["obiter_dicta"] = submission.get("obiter_dicta")
        analysis["dissenting_opinions"] = submission.get("dissenting_opinions")
    return analysis


def _read_edited_payload(payload: dict[str, Any], item: dict[str, Any]) -> dict[str, Any]:
    """Read an older payload, whose fields may be nested in `data` and have an `_edited` version that wins.

    `jurisdiction` is the law family there and `precise_jurisdiction` the country. `col_section` and
    `classification` hold every version, the last one being current. Fields may also have the names a
    submission uses, where `jurisdiction` is the country. A blank edit does not hide the original text.
    """
    fields = _json_object(payload.get("data")) if "data" in payload else payload

    def edited(*names: str) -> Any:
        return _first_filled(fields, *(f"{name}_edited" for name in names), *names)

    jurisdiction = edited("precise_jurisdiction")
    jurisdiction_type = edited("jurisdiction")
    if jurisdiction is None and not _is_law_family(jurisdiction_type):
        jurisdiction, jurisdiction_type = jurisdiction_type, None
    analysis = {
        "case_citation": (
            _first_filled(fields, "case_citation_edited") or item.get("case_citation") or payload.get("case_citation")
        ),
        "date": _decision_date(fields),
        "jurisdiction": jurisdiction,
        "jurisdiction_type": jurisdiction_type,
        "model": item.get("model") or payload.get("model"),
        "theme": _last_entry(edited("classification")) or edited("themes"),
        "abstract": edited("abstract", "summary"),
        "relevant_facts": edited("relevant_facts", "facts"),
        "pil_provisions": edited("pil_provisions", "legal_provisions"),
        "choice_of_law_issue": edited("choice_of_law_issue", "col_issue"),
        "choice_of_law_sections": _last_entry(edited("col_section"))
        or _plain_text("choice_of_law_sections", edited("choice_of_law_sections", "col_sections"), "\n\n"),
        "courts_position": edited("courts_position"),
    }
    if _keeps_opinions(jurisdiction, jurisdiction_type, stated_common_law=edited("is_common_law", "common_law")):
        analysis["obiter_dicta"] = edited("obiter_dicta")
        analysis["dissenting_opinions"] = edited("dissenting_opinions")
    return analysis


def _is_law_family(jurisdiction: Any) -> bool:
    """Return whether an older `jurisdiction` names a kind of legal system, such as "Common law", and not a country."""
    return bool(re.search(r"\b(law|jurisdiction|civil|common|mixed|unknown|court)\b", str(jurisdiction or ""), re.IGNORECASE))


def _keeps_opinions(jurisdiction: Any, jurisdiction_type: Any, *, stated_common_law: Any = None) -> bool:
    """Return whether obiter dicta and dissenting opinions are published: for common law and Indian decisions."""
    return _is_common_law(stated_common_law, jurisdiction_type) or requires_common_law_steps(None, str(jurisdiction or ""))


def _is_common_law(stated: Any, jurisdiction_type: Any) -> bool:
    """Return whether a decision is from a common law jurisdiction: as stated, or else by its law family."""
    if isinstance(stated, bool):
        return stated
    if isinstance(stated, str):
        return stated.strip().lower() in {"true", "1", "yes", "y", "common", "common law"}
    return isinstance(jurisdiction_type, str) and "common" in jurisdiction_type.lower()


def _is_older_payload(payload: dict[str, Any]) -> bool:
    """Check if a payload nests its fields in `data` or keeps edits in separate `_edited` fields."""
    return "data" in payload or any(key.endswith("_edited") for key in payload)


def _is_step_results(payload: dict[str, Any]) -> bool:
    """Check if a payload holds the analyzer's own step results, as it does until the analysis is submitted."""
    return not _is_older_payload(payload) and any(
        isinstance(payload.get(step), dict) for step, _, _ in ANALYZER_STEP_FIELDS.values()
    )


def _is_submission(payload: dict[str, Any]) -> bool:
    """Check if a payload has the flat fields of a submission."""
    return not _is_older_payload(payload) and any(key in payload for key in ("abstract", "courts_position", "legal_provisions"))


def _submission_from_steps(steps: dict[str, Any]) -> dict[str, Any]:
    """Return analyzer step results as a submission, without their reasoning and evidence.

    Placeholders such as "NA" are left out: they mean the decision has no such content.

    Raises:
        StructuredDataError: a step result does not have the expected key.
    """
    submission: dict[str, Any] = {}
    for field, (step, key, separator) in ANALYZER_STEP_FIELDS.items():
        result = steps.get(step)
        text = _plain_text(field, result.get(key, result) if isinstance(result, dict) else result, separator)
        if text is not None and not is_placeholder_text(str(text)):
            submission[field] = text

    jurisdiction = steps.get(persisted_key(AnalysisStep.JURISDICTION_DETECTION))
    if isinstance(jurisdiction, dict):
        name = jurisdiction.get("precise_jurisdiction")
        if name and not is_placeholder_text(str(name)):
            submission["jurisdiction"] = name
        submission["raw_data"] = {"jurisdiction": {**jurisdiction, "precise_jurisdiction": submission.get("jurisdiction")}}
    return submission


def _extracted_identifier(payload: dict[str, Any]) -> str:
    """Return the case number the analyzer extracted, from its step results or their copy in a submission."""
    results = payload if _is_step_results(payload) else _json_object(payload.get("raw_data")).get("analysisResults")
    identifier = _json_object(_json_object(results).get("case_citation")).get("identifier")
    return identifier.strip() if isinstance(identifier, str) else ""


def _plain_text(field: str, value: Any, separator: str = ", ") -> Any:
    """Return the value of a field as it may be published: lists of texts joined, other plain values unchanged.

    Raises:
        StructuredDataError: the value is structured data.
    """
    if isinstance(value, list):
        return separator.join(str(_plain_text(field, entry)).strip() for entry in value if entry not in (None, "")) or None
    if isinstance(value, dict):
        raise StructuredDataError(field)
    return value


def _json_object(value: Any) -> dict[str, Any]:
    """Return a stored object, which may be JSON text, or an empty one when it cannot be read."""
    if isinstance(value, str) and value:
        try:
            value = json.loads(value)
        except ValueError:
            logger.warning("Ignoring malformed JSON in a case analysis")
    return value if isinstance(value, dict) else {}


def _last_entry(value: Any) -> Any:
    """Return the last entry of a list that is not blank, or any other value unchanged."""
    if not isinstance(value, list):
        return value
    return next((entry for entry in reversed(value) if entry is not None and str(entry).strip()), None)


def _first_filled(fields: dict[str, Any], *keys: str) -> Any:
    """Return the first value that is not blank, by key and ignoring case and punctuation in the names."""

    def norm(name: str) -> str:
        return "".join(ch.lower() for ch in name if ch.isalnum())

    normalized = {norm(name): value for name, value in fields.items()}
    values = (normalized.get(norm(key)) for key in keys)
    return next((value for value in values if value not in (None, [], {}) and str(value).strip()), None)


def _decision_date(fields: dict[str, Any]) -> Any:
    """Return the submitted decision date, edited values first, or None when every date field is blank.

    The submission time is never a substitute: it would be published as the date of the court decision.
    """
    return _first_filled(fields, *DECISION_DATE_KEYS)
