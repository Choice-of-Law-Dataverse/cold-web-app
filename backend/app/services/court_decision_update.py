"""Updates of existing court decisions with the results of a case analysis.

A moderator first compares the analysis with the published record, then picks the fields to
write. Fields are named by their NocoDB titles, which both the read and the write use. Obiter
dicta and dissenting opinions are chosen separately but written into the Court's Position.
"""

import hashlib
import json
import logging
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.exc import SQLAlchemyError

from app.services.database import Database
from app.services.moderation_writer import MainDBWriter, parse_day
from app.services.nocodb import COURT_DECISIONS_TABLE_ID, NocoDBService
from app.services.suggestion_approval import (
    COURTS_POSITION_FIELD,
    JURISDICTIONS_FIELD,
    OPINION_LABELS,
    PDF_FIELD,
    handle_pdf_upload,
    link_jurisdictions,
    merge_opinions,
    normalize_for_approval,
    prepare_nocodb_data,
    resolve_jurisdiction_ids,
    submitted_pdf,
)

logger = logging.getLogger(__name__)

CITATION_FIELD = "Case Citation"
DATE_FIELD = "Date"
INTERNAL_NOTES_FIELD = "Internal Notes"
JUDGMENT_DATE_FIELD = "Date of Judgment"
VERSION_FIELD = "UpdatedAt"

NUMBER_SEPARATORS = "(?<=[0-9])[./-](?=[0-9])"
"""Punctuation within a case number, which courts and CoLD write differently. Valid in both Python and PostgreSQL."""

MAX_CASE_NUMBERS = 10


class CourtDecisionNotFoundError(LookupError):
    """Raised when no court decision has the given CoLD ID."""


class CourtDecisionChangedError(Exception):
    """Raised when a court decision no longer matches what the moderator compared."""


class CourtDecisionAmbiguousError(Exception):
    """Raised when several court decisions share a CoLD ID, so an update could change the wrong one."""

    def __init__(self, cold_id: str) -> None:
        super().__init__(f"Several court decisions have the CoLD ID {cold_id}")


class CourtDecisionNotWrittenError(RuntimeError):
    """Raised when none of the chosen fields could be added to a court decision."""

    def __init__(self, cold_id: str, fields: Sequence[str]) -> None:
        super().__init__(f"Nothing was saved to {cold_id}. These could not be added: {', '.join(fields)}")


@dataclass(frozen=True)
class FieldChange:
    """A field the analysis can write: its value in the record and the value it would get."""

    field: str
    current: str | None
    proposed: str


def _with_merged_opinions(chosen: list[FieldChange]) -> list[FieldChange]:
    """Replace chosen opinions with one change of the Court's Position.

    They follow the chosen position, or else the one the record has.
    """
    parts = {change.field: change for change in chosen if change.field in {COURTS_POSITION_FIELD, *OPINION_LABELS}}
    if not parts.keys() & OPINION_LABELS.keys():
        return chosen
    current = next(iter(parts.values())).current
    texts = {COURTS_POSITION_FIELD: current, **{title: change.proposed for title, change in parts.items()}}
    merged = FieldChange(COURTS_POSITION_FIELD, current, merge_opinions(texts)[COURTS_POSITION_FIELD])
    return [*(change for change in chosen if change.field not in parts), merged]


@dataclass(frozen=True)
class CourtDecisionComparison:
    """An existing court decision and the fields in which an analysis differs from it.

    `version` identifies both the record and the proposal that were compared.
    """

    record_id: int
    cold_id: str
    case_citation: str | None
    version: str
    changes: list[FieldChange]

    def select(self, fields: Sequence[str], version: str) -> list[FieldChange]:
        """Return the changes the chosen fields make to the record, with chosen opinions merged into its position.

        Raises:
            CourtDecisionChangedError: this is not the comparison of `version`, or lacks a chosen field.
        """
        selected = set(fields)
        chosen = [change for change in self.changes if change.field in selected]
        if version != self.version or not chosen or len(chosen) != len(selected):
            raise CourtDecisionChangedError(self.cold_id)
        return _with_merged_opinions(chosen)


@dataclass(frozen=True)
class CourtDecisionUpdate:
    """The outcome of an update: what was written, what it replaced and what could not be written."""

    record_id: int
    cold_id: str
    updated_fields: list[str]
    previous_values: dict[str, str | None]
    failed_fields: list[str] = field(default_factory=list)


def case_number_pattern(query: str) -> str | None:
    """Return a pattern for the case numbers in a query, to match against text without `NUMBER_SEPARATORS`.

    Shorter numbers are left to the word search: years and page numbers would match unrelated decisions.
    Only the first `MAX_CASE_NUMBERS` count, so that a long query cannot slow the search down.
    """
    numbers = re.findall("[0-9]{5,}", re.sub(NUMBER_SEPARATORS, "", query))
    return f"(^|[^0-9])({'|'.join(list(dict.fromkeys(numbers))[:MAX_CASE_NUMBERS])})([^0-9]|$)" if numbers else None


def search_court_decisions(query: str, page: int, page_size: int) -> dict[str, Any]:
    """Look up live titles and citations, including decisions created since the last index refresh.

    A decision matches when it has every word of the query, or one of its numbers of five or more digits,
    however punctuated.
    """
    rows = Database().execute_query(
        """
        SELECT cold_id, case_title, case_citation, date, count(*) OVER () AS total
        FROM data_views.rel_court_decisions
        CROSS JOIN LATERAL (
            SELECT COALESCE(
                regexp_replace(concat_ws(' ', case_title, case_citation), CAST(:separators AS text), '', 'g')
                    ~ CAST(:case_numbers AS text),
                false
            ) AS same_number
        ) AS numbers
        WHERE cold_id IS NOT NULL AND (
            lower(cold_id) = lower(:query)
            OR same_number
            OR to_tsvector('simple', concat_ws(' ', case_title, case_citation)) @@ plainto_tsquery('simple', :query)
        )
        ORDER BY (lower(cold_id) = lower(:query)) DESC,
                 (lower(case_citation) = lower(:query)) DESC NULLS LAST, same_number DESC, id
        LIMIT :limit OFFSET :offset
        """,
        {
            "query": query.strip(),
            "separators": NUMBER_SEPARATORS,
            "case_numbers": case_number_pattern(query),
            "limit": page_size,
            "offset": (page - 1) * page_size,
        },
    )
    return {"total_matches": rows[0]["total"] if rows else 0, "results": rows}


def find_court_decision_id(cold_id: str) -> int:
    """Return the record id of the court decision with a CoLD ID.

    Raises:
        CourtDecisionNotFoundError: no court decision has `cold_id`.
        CourtDecisionAmbiguousError: several court decisions have `cold_id`.
    """
    rows = Database().execute_query(
        "SELECT DISTINCT id FROM data_views.rel_court_decisions WHERE cold_id = :cold_id LIMIT 2",
        {"cold_id": cold_id},
    )
    if not rows:
        raise CourtDecisionNotFoundError(cold_id)
    if len(rows) > 1:
        raise CourtDecisionAmbiguousError(cold_id)
    return int(rows[0]["id"])


def current_cold_id(record_id: int, previous: str) -> str:
    """Return the CoLD ID a court decision has now, which changes when its jurisdiction is linked.

    Falls back to `previous` when it cannot be read, because the decision itself is already saved.
    """
    try:
        rows = Database().execute_query(
            "SELECT cold_id FROM data_views.rel_court_decisions WHERE id = :record_id LIMIT 1",
            {"record_id": record_id},
        )
    except SQLAlchemyError:
        logger.exception("Could not read the CoLD ID of court decision %d again", record_id)
        return previous
    return (rows[0]["cold_id"] if rows else None) or previous


def _text(value: Any) -> str | None:
    if value is None:
        return None
    return str(value).strip() or None


def _proposed_text(title: str, current: str | None, value: Any) -> str | None:
    """Return the text a field would get.

    Internal notes are added to, never replaced. The general date is only filled when empty,
    because in existing records it is often the publication date. The date of judgment is
    proposed only when it names another day.
    """
    proposed = _text(value)
    if title == DATE_FIELD:
        return current or proposed
    if title == JUDGMENT_DATE_FIELD:
        return current if parse_day(current) == parse_day(proposed) else proposed
    if title != INTERNAL_NOTES_FIELD or current is None or proposed is None:
        return proposed
    return current if proposed in current else f"{current}\n\n{proposed}"


def _position_changes(current: str | None, position: Any, opinions: dict[str, Any]) -> list[FieldChange]:
    """Return the changes an analysis offers to the Court's Position, each part on its own.

    An opinion the record already has is not offered again, and stays when the position is replaced.
    """
    kept = {title: text for title, text in opinions.items() if current and f"{OPINION_LABELS[title]}: {text}" in current}
    changes = [FieldChange(title, current, text) for title, text in opinions.items() if title not in kept]
    if _text(position):
        proposed = _text(merge_opinions({COURTS_POSITION_FIELD: position, **kept})[COURTS_POSITION_FIELD])
        if proposed is not None and proposed != current:
            changes.insert(0, FieldChange(COURTS_POSITION_FIELD, current, proposed))
    return changes


class CourtDecisionUpdater:
    """Compares a case analysis with an existing court decision and writes the chosen fields to it."""

    def __init__(self, writer: MainDBWriter, nocodb: NocoDBService) -> None:
        self._writer = writer
        self._nocodb = nocodb

    def compare(self, item: dict[str, Any], cold_id: str) -> CourtDecisionComparison:
        """Return the fields of the court decision that the analysis would change.

        A jurisdiction or PDF is offered only when the record has none: both are lists, so
        writing them would add a second entry instead of replacing the first.

        Raises:
            CourtDecisionNotFoundError: no court decision has `cold_id`.
            CourtDecisionAmbiguousError: several court decisions have `cold_id`.
        """
        record_id = find_court_decision_id(cold_id)
        data = self._court_decision_data(item)
        values = prepare_nocodb_data(self._writer, data)
        opinions = {title: values.pop(title) for title in OPINION_LABELS if title in values}
        if opinions:
            values.setdefault(COURTS_POSITION_FIELD, None)
        row = self._read_fields(record_id, {CITATION_FIELD, JURISDICTIONS_FIELD, PDF_FIELD, VERSION_FIELD, *values})

        changes: list[FieldChange] = []
        for title, value in values.items():
            current = _text(row[title])
            if title == COURTS_POSITION_FIELD:
                changes.extend(_position_changes(current, value, opinions))
                continue
            proposed = _proposed_text(title, current, value)
            if proposed is not None and proposed != current:
                changes.append(FieldChange(title, current, proposed))

        jurisdiction = _text(data.get("jurisdiction"))
        if jurisdiction and not row[JURISDICTIONS_FIELD]:
            changes.append(FieldChange(JURISDICTIONS_FIELD, None, jurisdiction))

        pdf_url, file_name = submitted_pdf(item)
        if pdf_url and not row[PDF_FIELD]:
            changes.append(FieldChange(PDF_FIELD, None, _text(file_name) or "Submitted PDF"))

        compared = {title: row[title] for title in (*values, CITATION_FIELD, VERSION_FIELD)}
        compared[PDF_FIELD] = bool(row[PDF_FIELD])
        compared[JURISDICTIONS_FIELD] = bool(row[JURISDICTIONS_FIELD])
        snapshot = json.dumps(
            [item["id"], item.get("moderation_status"), cold_id, record_id, compared, data, pdf_url, file_name],
            sort_keys=True,
        )
        return CourtDecisionComparison(
            record_id=record_id,
            cold_id=cold_id,
            case_citation=_text(row[CITATION_FIELD]),
            version=hashlib.sha256(snapshot.encode()).hexdigest(),
            changes=changes,
        )

    def update(
        self, item: dict[str, Any], comparison: CourtDecisionComparison, fields: Sequence[str], version: str
    ) -> CourtDecisionUpdate:
        """Write the chosen fields of the analysis to the court decision, leaving the others unchanged.

        A jurisdiction or PDF that cannot be added is reported in `failed_fields` when another
        field was written.

        Raises:
            CourtDecisionChangedError: the record changed since `version`, or a chosen field
                is not one the analysis would change.
            CourtDecisionNotWrittenError: none of the chosen fields could be written.
            WriteOutcomeUnknownError: a field may or may not have been written.
        """
        chosen = comparison.select(fields, version)
        values = {change.field: change.proposed for change in chosen if change.field not in {JURISDICTIONS_FIELD, PDF_FIELD}}
        if values:
            self._nocodb.update_row(COURT_DECISIONS_TABLE_ID, comparison.record_id, values)

        failed: list[str] = []
        if JURISDICTIONS_FIELD in fields:
            jurisdiction_ids = resolve_jurisdiction_ids(self._nocodb, self._court_decision_data(item))
            if not link_jurisdictions(self._nocodb, jurisdiction_ids, comparison.record_id):
                failed.append(JURISDICTIONS_FIELD)
        if PDF_FIELD in fields:
            pdf_url, file_name = submitted_pdf(item)
            if not handle_pdf_upload(self._nocodb, pdf_url, file_name, comparison.record_id):
                failed.append(PDF_FIELD)

        updated = [change for change in chosen if change.field not in failed]
        if not updated:
            raise CourtDecisionNotWrittenError(comparison.cold_id, failed)
        cold_id = comparison.cold_id
        if any(change.field == JURISDICTIONS_FIELD for change in updated):
            cold_id = current_cold_id(comparison.record_id, cold_id)
        return CourtDecisionUpdate(
            record_id=comparison.record_id,
            cold_id=cold_id,
            updated_fields=[change.field for change in updated],
            previous_values={change.field: change.current for change in updated},
            failed_fields=failed,
        )

    def _read_fields(self, record_id: int, fields: set[str]) -> dict[str, Any]:
        """Return the fields of the record, refusing a response that lacks one: it would look empty and be overwritten."""
        row = self._nocodb.get_row(COURT_DECISIONS_TABLE_ID, str(record_id), sorted(fields))
        missing = fields - row.keys()
        if missing:
            raise RuntimeError(f"NocoDB did not return {', '.join(sorted(missing))} of court decision {record_id}")
        return row

    def _court_decision_data(self, item: dict[str, Any]) -> dict[str, Any]:
        normalized, _ = normalize_for_approval(item)
        return self._writer.prepare_case_analyzer_for_court_decisions(normalized)
