"""Stores case analyses and decides which changes each stage of their life allows."""

from collections.abc import Generator, Mapping
from contextlib import contextmanager
from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.auth import extract_user_identity
from app.case_analyzer.resume import ANALYSIS_STEP_KEYS
from app.case_analyzer.steps import AnalysisStep
from app.schemas.feedback import FeedbackModerationStatus
from app.services.db_manager import suggestions_db_manager
from app.services.suggestions import (
    TERMINAL_STATUSES,
    SuggestionAlreadyModeratedError,
    SuggestionNotFoundError,
    parse_json,
    to_jsonable,
)
from app.services.suggestions_schema import suggestions_case_analyzer

SUBMITTED_STATUSES = TERMINAL_STATUSES | {FeedbackModerationStatus.PENDING.value}

DECIDABLE_STATUSES = frozenset({FeedbackModerationStatus.PENDING.value, "completed"})

_NO_CITATION = frozenset({"", "na", "n/a", "none", "not applicable", "unknown"})


class AnalysisSubmittedError(Exception):
    """Raised when its author would change a case analysis that was already submitted for moderation."""

    def __init__(self, status: str) -> None:
        super().__init__(f"Draft already submitted for moderation (status: {status})")
        self.status = status


class AnalysisUnfinishedError(Exception):
    """Raised when a moderator would decide on a case analysis whose results are not complete."""

    def __init__(self, status: str) -> None:
        super().__init__(f"This analysis is not finished and cannot be approved or rejected (status: {status})")
        self.status = status


class PendingDecisionUpdateError(Exception):
    """An interrupted write must be reconciled before another moderation decision."""

    def __init__(self) -> None:
        super().__init__("Check the unfinished court decision write before continuing.")


def require_open(status: str | None) -> None:
    """Refuse an analysis that its author can no longer change.

    Raises:
        AnalysisSubmittedError: the analysis was submitted for moderation or already decided.
    """
    if status is not None and status in SUBMITTED_STATUSES:
        raise AnalysisSubmittedError(status)


def _require_no_pending_operation(record: dict[str, Any]) -> None:
    """Refuse an analysis while an interrupted court decision write awaits its outcome.

    Raises:
        PendingDecisionUpdateError: the outcome of the write is not recorded yet.
    """
    if record["data"].get("pending_court_decision"):
        raise PendingDecisionUpdateError


def _persistable_citation(value: Any) -> str | None:
    """Return a citation to store in the searchable column, mapping model placeholders to SQL null."""
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    return None if stripped.lower().rstrip(".") in _NO_CITATION else stripped


def _stored_object(value: Any) -> dict[str, Any]:
    """Return a stored JSON object, or an empty one when the column is empty or holds anything else."""
    parsed = parse_json(value)
    return parsed if isinstance(parsed, dict) else {}


def _record(row: Mapping[Any, Any]) -> dict[str, Any]:
    """Return a row with parsed JSON; `payload` is the submitted text, else the results, else the upload data."""
    data = _stored_object(row["data"])
    analyzer = _stored_object(row["analyzer"])
    submitted = _stored_object(row["submitted_data"]) or None
    return {
        "id": row["id"],
        "created_at": row["created_at"],
        "username": row["username"],
        "user_email": row["user_email"],
        "model": row["model"],
        "case_citation": row["case_citation"],
        "payload": submitted or analyzer or data,
        "data": data,
        "analyzer": analyzer,
        "submitted_data": submitted,
        "moderation_status": row["moderation_status"],
    }


def _shown_citation(record: dict[str, Any]) -> str | None:
    """Return the citation an analysis is listed by: the submitted one, else the extracted one, if it is text."""
    submitted = (record["submitted_data"] or {}).get("case_citation")
    extracted = record["analyzer"].get("case_citation")
    if isinstance(extracted, dict):
        extracted = extracted.get("case_citation")
    candidates = (submitted, record["case_citation"], extracted, record["data"].get("case_citation"))
    return next(filter(None, map(_persistable_citation, candidates)), None)


class LockedAnalysis:
    """An undecided case analysis that no one else can change until its moderation transaction ends."""

    def __init__(self, session: Session, table: sa.Table, item: dict[str, Any]) -> None:
        self._session = session
        self._table = table
        self.item = item

    def save_data(self, data: dict[str, Any]) -> None:
        """Replace the metadata of the analysis without changing its status."""
        self.item["data"] = to_jsonable(data)
        self._update(data=self.item["data"])

    def record_decision(self, status: str, moderator: str, *, note: str = "", merged_id: int | None = None) -> None:
        """Mark the analysis approved or rejected, with the court decision it was published to."""
        if status not in TERMINAL_STATUSES:
            raise ValueError("status must be 'approved' or 'rejected'")
        decision: dict[str, Any] = {"moderation_status": status, "moderated_by": moderator, "moderation_note": note}
        if merged_id is not None:
            decision["merged_record_id"] = int(merged_id)
        self.item["data"] = to_jsonable({**self.item["data"], **decision})
        self._update(data=self.item["data"], moderation_status=status)

    def lock_court_decision(self, record_id: int) -> None:
        """Serialize updates of one court decision from different analyses until the transaction ends."""
        self._session.execute(
            sa.text("SELECT pg_advisory_xact_lock(hashtext('Court_Decisions'), :record_id)"), {"record_id": record_id}
        )

    def _update(self, **values: Any) -> None:
        self._session.execute(sa.update(self._table).where(self._table.c.id == self.item["id"]).values(**values))


class CaseAnalysisStore:
    """Keeps each case analysis from upload to moderation decision.

    An analysis is open until its author submits it: it can be analyzed, resumed and analyzed
    again. Once submitted it belongs to the moderators, and analysis runs cannot change it.
    Every change checks this under a lock on the row, so callers need no check of their own.

    Uses the suggestions pool that the application lifespan initializes.
    """

    def __init__(self, table: sa.Table = suggestions_case_analyzer) -> None:
        self._table = table

    def create_draft(self, file_name: str, pdf_url: str, user: dict[str, Any]) -> int:
        """Store an uploaded decision for its author and return the id of the new draft."""
        statement = (
            self._table.insert()
            .values(
                data={"file_name": file_name, "pdf_url": pdf_url, "moderation_status": "draft"},
                moderation_status="draft",
                user_email=extract_user_identity(user),
                username=user.get("name") or None,
            )
            .returning(self._table.c.id)
        )
        with suggestions_db_manager.get_session() as session:
            new_id = session.execute(statement).scalar_one()
            session.commit()
            return int(new_id)

    def get(self, analysis_id: int) -> dict[str, Any] | None:
        """Return an analysis, or None when it does not exist."""
        with suggestions_db_manager.get_session() as session:
            row = session.execute(sa.select(self._table).where(self._table.c.id == analysis_id)).mappings().first()
            return None if row is None else _record(row)

    def list_analyses(self, *, pending_only: bool = False, limit: int = 100) -> list[dict[str, Any]]:
        """Return the newest analyses, optionally only those submitted and waiting for a decision.

        `case_citation` is the submitted citation, or else the extracted one.
        """
        query = sa.select(self._table).order_by(self._table.c.created_at.desc()).limit(limit)
        if pending_only:
            query = query.where(self._table.c.moderation_status == FeedbackModerationStatus.PENDING)
        with suggestions_db_manager.get_session() as session:
            records = [_record(row) for row in session.execute(query).mappings()]
        return [{**record, "case_citation": _shown_citation(record)} for record in records]

    def list_for_author(self, user_email: str, limit: int = 100) -> list[dict[str, Any]]:
        """Return a summary of the newest analyses of one author."""
        query = (
            sa.select(self._table)
            .where(self._table.c.user_email == user_email)
            .order_by(self._table.c.created_at.desc())
            .limit(limit)
        )
        with suggestions_db_manager.get_session() as session:
            records = [_record(row) for row in session.execute(query).mappings()]
        return [
            {
                "id": record["id"],
                "created_at": record["created_at"].isoformat() if record["created_at"] else None,
                "case_citation": _shown_citation(record),
                "file_name": record["data"].get("file_name"),
                "moderation_status": record["moderation_status"] or "draft",
            }
            for record in records
        ]

    def start(self, analysis_id: int, *, resume: bool, jurisdiction: dict[str, Any] | None = None) -> dict[str, Any]:
        """Mark an analysis as running and return the stored results the run can continue from.

        A run that does not resume drops the results of earlier runs, which may belong to
        another jurisdiction. A `jurisdiction` chosen by the author replaces the detected one.

        Raises:
            SuggestionNotFoundError: the analysis does not exist.
            AnalysisSubmittedError: the analysis was submitted for moderation.
        """
        with self._change_open(analysis_id) as (session, record):
            results = {key: value for key, value in record["analyzer"].items() if resume or key not in ANALYSIS_STEP_KEYS}
            if jurisdiction is not None:
                results["jurisdiction"] = to_jsonable(jurisdiction)
            self._update(session, analysis_id, analyzer=results, moderation_status="analyzing")
        return results

    def save_step(self, analysis_id: int, step: str, result: dict[str, Any]) -> None:
        """Store the result of one step, and its citation in the searchable column too.

        Raises:
            SuggestionNotFoundError: the analysis does not exist.
            AnalysisSubmittedError: the analysis was submitted for moderation.
        """
        with self._change_open(analysis_id) as (session, record):
            values: dict[str, Any] = {"analyzer": {**record["analyzer"], step: to_jsonable(result)}}
            if step == AnalysisStep.CASE_CITATION:
                values["case_citation"] = _persistable_citation(result.get("case_citation"))
            self._update(session, analysis_id, **values)

    def complete(self, analysis_id: int) -> None:
        """Mark a run as finished, so its author can review and submit it.

        Raises:
            SuggestionNotFoundError: the analysis does not exist.
            AnalysisSubmittedError: the analysis was submitted for moderation.
        """
        with self._change_open(analysis_id) as (session, _):
            self._update(session, analysis_id, moderation_status="completed")

    def fail(self, analysis_id: int, error: dict[str, Any] | None = None) -> None:
        """Mark a run as failed, keeping its results so that it can be resumed.

        Raises:
            SuggestionNotFoundError: the analysis does not exist.
            AnalysisSubmittedError: the analysis was submitted for moderation.
        """
        with self._change_open(analysis_id) as (session, record):
            results = record["analyzer"] if error is None else {**record["analyzer"], "error": error}
            self._update(session, analysis_id, analyzer=results, moderation_status="failed")

    def submit(self, analysis_id: int, submitted_data: dict[str, Any]) -> None:
        """Hand the text its author reviewed to the moderators.

        Raises:
            SuggestionNotFoundError: the analysis does not exist.
            AnalysisSubmittedError: the analysis was submitted before.
            PendingDecisionUpdateError: an interrupted court decision write awaits its outcome.
        """
        with self._change_open(analysis_id) as (session, record):
            _require_no_pending_operation(record)
            self._update(
                session,
                analysis_id,
                submitted_data=to_jsonable(submitted_data),
                data={key: value for key, value in record["data"].items() if key != "full_text"},
                moderation_status=FeedbackModerationStatus.PENDING.value,
            )

    @contextmanager
    def lock_for_decision(self, analysis_id: int, *, resume_operation: bool = False) -> Generator[LockedAnalysis]:
        """Lock an undecided analysis for the duration of one moderation decision.

        Moderators decide on submitted and finished analyses, and on older ones without a status.
        `resume_operation` continues a write that already passed this check.

        A concurrent decision waits for the lock, then sees the recorded decision and raises
        `SuggestionAlreadyModeratedError`. What the block does to the yielded analysis is
        committed when it exits normally and rolled back when it raises.

        Raises:
            SuggestionNotFoundError: the analysis does not exist.
            SuggestionAlreadyModeratedError: the analysis already carries a decision.
            PendingDecisionUpdateError: an interrupted write awaits its outcome and `resume_operation` is not set.
            AnalysisUnfinishedError: the analysis is not finished and `resume_operation` is not set.
        """
        with self._change(analysis_id) as (session, record):
            if record["moderation_status"] in TERMINAL_STATUSES:
                raise SuggestionAlreadyModeratedError(record["moderation_status"])
            if not resume_operation:
                _require_no_pending_operation(record)
                if record["moderation_status"] and record["moderation_status"] not in DECIDABLE_STATUSES:
                    raise AnalysisUnfinishedError(record["moderation_status"])
            yield LockedAnalysis(session, self._table, record)

    def delete(self, analysis_id: int) -> None:
        """Delete an analysis.

        Raises:
            SuggestionNotFoundError: the analysis does not exist.
            PendingDecisionUpdateError: an interrupted court decision write awaits its outcome.
        """
        with self._change(analysis_id) as (session, record):
            _require_no_pending_operation(record)
            session.execute(sa.delete(self._table).where(self._table.c.id == analysis_id))

    @contextmanager
    def _change(self, analysis_id: int) -> Generator[tuple[Session, dict[str, Any]]]:
        """Lock a row for one change, committed when the block exits normally and rolled back when it raises."""
        query = sa.select(self._table).where(self._table.c.id == analysis_id).with_for_update()
        with suggestions_db_manager.get_session() as session:
            row = session.execute(query).mappings().first()
            if row is None:
                raise SuggestionNotFoundError(f"Case analysis {analysis_id} not found")
            yield session, _record(row)
            session.commit()

    @contextmanager
    def _change_open(self, analysis_id: int) -> Generator[tuple[Session, dict[str, Any]]]:
        with self._change(analysis_id) as (session, record):
            require_open(record["moderation_status"])
            yield session, record

    def _update(self, session: Session, analysis_id: int, **values: Any) -> None:
        session.execute(sa.update(self._table).where(self._table.c.id == analysis_id).values(**values))
