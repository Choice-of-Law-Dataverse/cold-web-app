"""Updates of existing court decisions with the results of a case analysis.

A moderator first compares the analysis with the published record, then picks the fields to
write. Fields are named by their NocoDB titles, which both the read and the write use.
"""

import hashlib
import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from app.services.database import Database
from app.services.moderation_writer import MainDBWriter
from app.services.nocodb import COURT_DECISIONS_TABLE_ID, NocoDBService
from app.services.suggestion_approval import (
    handle_pdf_upload,
    link_jurisdictions,
    normalize_for_approval,
    prepare_nocodb_data,
    resolve_jurisdiction_ids,
    submitted_pdf,
)

CITATION_FIELD = "Case Citation"
INTERNAL_NOTES_FIELD = "Internal Notes"
JURISDICTIONS_FIELD = "Jurisdictions"
PDF_FIELD = "Official Source (PDF)"
VERSION_FIELD = "UpdatedAt"


class CourtDecisionNotFoundError(LookupError):
    """Raised when no court decision has the given CoLD ID."""


class CourtDecisionChangedError(Exception):
    """Raised when a court decision no longer matches what the moderator compared."""


@dataclass(frozen=True)
class FieldChange:
    """A field the analysis can write: its value in the record and the value it would get."""

    field: str
    current: str | None
    proposed: str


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
        selected = set(fields)
        chosen = [change for change in self.changes if change.field in selected]
        if version != self.version or not chosen or len(chosen) != len(selected):
            raise CourtDecisionChangedError(self.cold_id)
        return chosen


@dataclass(frozen=True)
class CourtDecisionUpdate:
    """The outcome of an update: what was written, what it replaced and what could not be written."""

    record_id: int
    cold_id: str
    updated_fields: list[str]
    previous_values: dict[str, str | None]
    failed_fields: list[str] = field(default_factory=list)


def search_court_decisions(query: str, page: int, page_size: int) -> dict[str, Any]:
    """Look up live titles and citations, including decisions created since the last index refresh."""
    rows = Database().execute_query(
        """
        SELECT cold_id, case_title, case_citation, date, count(*) OVER () AS total
        FROM data_views.rel_court_decisions
        WHERE cold_id IS NOT NULL AND (
            lower(cold_id) = lower(:query)
            OR to_tsvector('simple', concat_ws(' ', case_title, case_citation)) @@ plainto_tsquery('simple', :query)
        )
        ORDER BY (lower(cold_id) = lower(:query)) DESC,
                 (lower(case_citation) = lower(:query)) DESC NULLS LAST, id
        LIMIT :limit OFFSET :offset
        """,
        {"query": query.strip(), "limit": page_size, "offset": (page - 1) * page_size},
    )
    return {"total_matches": rows[0]["total"] if rows else 0, "results": rows}


def find_court_decision_id(cold_id: str) -> int | None:
    """Return the record id of the court decision with a CoLD ID, or None when there is none."""
    rows = Database().execute_query(
        "SELECT id FROM data_views.rel_court_decisions WHERE cold_id = :cold_id LIMIT 1",
        {"cold_id": cold_id},
    )
    return int(rows[0]["id"]) if rows else None


def _text(value: Any) -> str | None:
    if value is None:
        return None
    return str(value).strip() or None


def _proposed_text(title: str, current: str | None, value: Any) -> str | None:
    """Return the text a field would get. Internal notes are added to, never replaced."""
    proposed = _text(value)
    if title != INTERNAL_NOTES_FIELD or current is None or proposed is None:
        return proposed
    return current if proposed in current else f"{current}\n\n{proposed}"


class CourtDecisionUpdater:
    """Compares a case analysis with an existing court decision and writes the chosen fields to it."""

    def __init__(
        self,
        writer: MainDBWriter,
        nocodb: NocoDBService,
        find_record_id: Callable[[str], int | None] = find_court_decision_id,
    ) -> None:
        self._writer = writer
        self._nocodb = nocodb
        self._find_record_id = find_record_id

    def compare(self, item: dict[str, Any], cold_id: str) -> CourtDecisionComparison:
        """Return the fields of the court decision that the analysis would change.

        A jurisdiction or PDF is offered only when the record has none: both are lists, so
        writing them would add a second entry instead of replacing the first.

        Raises:
            CourtDecisionNotFoundError: no court decision has `cold_id`.
        """
        record_id = self._find_record_id(cold_id)
        if record_id is None:
            raise CourtDecisionNotFoundError(cold_id)
        data = self._court_decision_data(item)
        values = prepare_nocodb_data(self._writer, data)
        row = self._read_fields(record_id, {CITATION_FIELD, JURISDICTIONS_FIELD, PDF_FIELD, VERSION_FIELD, *values})

        changes: list[FieldChange] = []
        for title, value in values.items():
            current = _text(row[title])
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
            CourtDecisionNotFoundError: no court decision has `cold_id`.
            CourtDecisionChangedError: the record changed since `version`, or a chosen field
                is not one the analysis would change.
            RuntimeError: none of the chosen fields could be written.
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
        return CourtDecisionUpdate(
            record_id=comparison.record_id,
            cold_id=comparison.cold_id,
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
