"""Updates of existing court decisions with the results of a case analysis.

A moderator first compares the analysis with the published record, then picks the fields to
write. Fields are named by their NocoDB titles, which both the read and the write use. Obiter
dicta and dissenting opinions are compared and chosen separately but stored within the Court's Position.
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
from app.services.moderation_writer import PUBLISHED_DATE_FORMAT, MainDBWriter, parse_day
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
    split_opinions,
    submitted_pdf,
)

logger = logging.getLogger(__name__)

CITATION_FIELD = "Case Citation"
DATE_FIELD = "Date"
INTERNAL_NOTES_FIELD = "Internal Notes"
JUDGMENT_DATE_FIELD = "Date of Judgment"
VERSION_FIELD = "UpdatedAt"

POSITION_PARTS = {COURTS_POSITION_FIELD, *OPINION_LABELS}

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


@dataclass(frozen=True)
class CourtDecisionComparison:
    """An existing court decision and the fields in which an analysis differs from it.

    `version` identifies both the record and the proposal that were compared. `position` is the
    record's whole Court's Position, of which `changes` name the parts.
    """

    record_id: int
    cold_id: str
    case_citation: str | None
    version: str
    changes: list[FieldChange]
    position: str | None

    def select(self, fields: Sequence[str], version: str) -> list[FieldChange]:
        """Return the changes the chosen fields make to the record.

        Chosen parts of the Court's Position become one change, which keeps the parts that were not chosen.

        Raises:
            CourtDecisionChangedError: this is not the comparison of `version`, or lacks a chosen field.
        """
        selected = set(fields)
        chosen = [change for change in self.changes if change.field in selected]
        if version != self.version or not chosen or len(chosen) != len(selected):
            raise CourtDecisionChangedError(self.cold_id)
        parts = {change.field: change.proposed for change in chosen if change.field in POSITION_PARTS}
        if not parts:
            return chosen
        position = merge_opinions({**split_opinions(self.position), **parts})[COURTS_POSITION_FIELD]
        return [
            *(change for change in chosen if change.field not in parts),
            FieldChange(COURTS_POSITION_FIELD, self.position, position),
        ]


@dataclass(frozen=True)
class CourtDecisionUpdate:
    """The outcome of an update: what was written, what it replaced and what could not be written."""

    record_id: int
    cold_id: str
    updated_fields: list[str]
    previous_values: dict[str, str | None]
    failed_fields: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class SameDateDecisions:
    """Existing court decisions that may be the analyzed one, by its jurisdiction and judgment date.

    `jurisdiction` is None when CoLD does not know it, and `date` when the analysis names no full day.
    Without both, nothing was looked up.
    """

    jurisdiction: str | None
    date: str | None
    results: list[dict[str, Any]] = field(default_factory=list)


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


def find_same_date_decisions(jurisdiction: Any, decision_date: Any) -> SameDateDecisions:
    """Look up the live court decisions of a jurisdiction with a judgment date, however they are cited.

    A decision's general date stands in for a missing judgment date. Decisions with only the year follow
    those of the same day. January 1 counts as only a year, because CoLD also records years that way.
    """
    known = Database().execute_query(
        """
        SELECT name, alpha_3_code FROM data_views.base_jurisdictions
        WHERE lower(name) = lower(:jurisdiction) OR lower(alpha_3_code) = lower(:jurisdiction)
        LIMIT 1
        """,
        {"jurisdiction": _text(jurisdiction)},
    )
    name = known[0]["name"] if known else None
    day = parse_day(decision_date)
    if name is None or day is None:
        return SameDateDecisions(name, day.strftime(PUBLISHED_DATE_FORMAT) if day else None)
    published = day.strftime(PUBLISHED_DATE_FORMAT)
    year = published[-4:]
    rows = Database().execute_query(
        """
        SELECT cold_id, case_title, case_citation, dated.date
        FROM data_views.base_court_decisions
        CROSS JOIN LATERAL (
            SELECT left(COALESCE(CAST(date_of_judgment AS text), CAST(base_court_decisions.date AS text)), 10) AS date
        ) AS dated
        WHERE cold_id IS NOT NULL
            AND jurisdictions_alpha_3_code = :alpha_3_code
            AND (dated.date = ANY(:same_day) OR dated.date = ANY(:only_year))
        ORDER BY (dated.date = ANY(:same_day)) DESC, id
        """,
        {
            "alpha_3_code": known[0]["alpha_3_code"],
            "same_day": [day.isoformat(), published],
            "only_year": [year, f"{year}-01-01", f"01.01.{year}"],
        },
    )
    return SameDateDecisions(name, published, rows)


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
        stored_fields = {COURTS_POSITION_FIELD if title in OPINION_LABELS else title for title in values}
        row = self._read_fields(record_id, {CITATION_FIELD, JURISDICTIONS_FIELD, PDF_FIELD, VERSION_FIELD, *stored_fields})
        position = _text(row.get(COURTS_POSITION_FIELD))
        parts = split_opinions(position)

        changes: list[FieldChange] = []
        for title, value in values.items():
            current = parts.get(title) if title in POSITION_PARTS else _text(row[title])
            proposed = _proposed_text(title, current, value)
            if proposed is not None and proposed != current:
                changes.append(FieldChange(title, current, proposed))

        jurisdiction = _text(data.get("jurisdiction"))
        if jurisdiction and not row[JURISDICTIONS_FIELD]:
            changes.append(FieldChange(JURISDICTIONS_FIELD, None, jurisdiction))

        pdf_url, file_name = submitted_pdf(item)
        if pdf_url and not row[PDF_FIELD]:
            changes.append(FieldChange(PDF_FIELD, None, _text(file_name) or "Submitted PDF"))

        compared = {title: row[title] for title in (*stored_fields, CITATION_FIELD, VERSION_FIELD)}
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
            position=position,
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
