"""Moderation decisions on submitted suggestions: approve into CoLD, or reject."""

import logging
from collections.abc import Callable, Generator, Sequence
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import uuid4

import requests
from sqlalchemy.exc import SQLAlchemyError

from app.config import config
from app.services.azure_storage import download_blob_with_managed_identity
from app.services.case_analysis_store import CaseAnalysisStore, LockedAnalysis
from app.services.court_decision_update import (
    CourtDecisionAmbiguousError,
    CourtDecisionChangedError,
    CourtDecisionComparison,
    CourtDecisionUpdate,
    CourtDecisionUpdater,
    SameDateDecisions,
    current_cold_id,
    find_same_date_decisions,
)
from app.services.moderation_writer import MainDBWriter, SavedRecord, submitted_names
from app.services.nocodb import NocoDBService
from app.services.proposed_court_decision import (
    DATE_FIELD,
    JURISDICTIONS_FIELD,
    FieldSelection,
    ProposedCourtDecision,
    pdf_file_name,
    propose_court_decision,
    submitted_pdf,
)
from app.services.suggestion_approval import (
    add_jurisdiction_and_pdf,
    court_decision_exists,
    holds_created_text,
    insert_court_decision,
    normalize_domestic_instruments,
)
from app.services.suggestions import SuggestionNotFoundError, SuggestionService

logger = logging.getLogger(__name__)


def _keep_record(record: dict[str, Any]) -> None:
    """Leave an approved record as submitted."""


@dataclass(frozen=True)
class ModerationCategory:
    """A moderation queue: its URL slug, suggestions table, display label and CoLD target table.

    `normalize_record` adjusts an approved record in place before it is written to `target_table`.
    """

    slug: str
    table: str
    label: str
    target_table: str | None
    normalize_record: Callable[[dict[str, Any]], None] = field(default=_keep_record, compare=False)


CASE_ANALYZER = ModerationCategory("case-analyzer", "case_analyzer", "Case Analyzer", None)

MODERATION_CATEGORIES: tuple[ModerationCategory, ...] = (
    CASE_ANALYZER,
    ModerationCategory("court-decisions", "court_decisions", "Court Decisions", "Court_Decisions"),
    ModerationCategory(
        "domestic-instruments",
        "domestic_instruments",
        "Domestic Instruments",
        "Domestic_Instruments",
        normalize_record=normalize_domestic_instruments,
    ),
    ModerationCategory("regional-instruments", "regional_instruments", "Regional Instruments", "Regional_Instruments"),
    ModerationCategory(
        "international-instruments",
        "international_instruments",
        "International Instruments",
        "International_Instruments",
    ),
    ModerationCategory("literature", "literature", "Literature", "Literature"),
)

_CATEGORIES_BY_SLUG = {category.slug: category for category in MODERATION_CATEGORIES}

RESERVED_PAYLOAD_FIELDS = frozenset(
    {
        "submitter_email",
        "submitter_comments",
        "official_source_pdf",
        "source_pdf",
        "attachment",
        "category",
        "edit_entity_id",
    }
)

JURISDICTION_PAYLOAD_KEYS = ("jurisdiction", "jurisdiction_link")
"""Submitted fields that are saved as links to jurisdictions instead of in a column."""

THEME_PAYLOAD_KEYS = ("theme", "themes")
"""Submitted fields that are saved as links to existing themes instead of in a column."""

CASE_ANALYZER_APPROVAL_NOTE = "Automatically inserted into Court_Decisions table via NocoDB API"

NOTHING_WRITTEN_ERRORS = (
    CourtDecisionAmbiguousError,
    CourtDecisionChangedError,
    LookupError,
    RuntimeError,
    SQLAlchemyError,
    ValueError,
    requests.RequestException,
)
"""Failures of an update that leave the court decision as it was, unlike a `WriteOutcomeUnknownError`."""


class UnknownCategoryError(LookupError):
    """Raised when a slug names no moderation category."""


class SuggestedEditError(Exception):
    """Raised when approving a suggested edit of a record, which would create a second record instead."""

    def __init__(self, entity_id: str) -> None:
        super().__init__(
            f"This suggestion edits {entity_id}. Approving it would create a second record, "
            "so make the change in NocoDB and reject the suggestion to close it."
        )


class StaleReconciliationError(Exception):
    """The verified outcome does not belong to the operation that is waiting for one."""

    def __init__(self) -> None:
        super().__init__("This interrupted operation was already resolved or replaced. Reload the analysis.")


class NocoDBUnavailableError(Exception):
    """NocoDB did not answer before a new court decision was sent to it."""

    def __init__(self) -> None:
        super().__init__("NocoDB is not available, so no court decision was created. Try again in a moment")


class CreationRefusedError(Exception):
    """NocoDB explicitly declined a new court decision."""

    def __init__(self) -> None:
        super().__init__("NocoDB refused the new court decision. Review the fields before trying again")


class CreationVerificationError(Exception):
    """An entered record ID could not be verified in the court decisions table."""

    def __init__(self) -> None:
        super().__init__("Could not confirm this court decision in NocoDB. Check the record ID and try again")


class CreatedRecordExistsError(Exception):
    """A new court decision was reported as absent, but NocoDB still has it."""

    def __init__(self, record_id: int) -> None:
        super().__init__(f"Record {record_id} still exists in NocoDB. Approve it, or delete it there first")


class SubmittedPdfMissingError(LookupError):
    """Raised when a case analysis has no submitted PDF."""

    def __init__(self) -> None:
        super().__init__("This analysis has no submitted PDF")


@dataclass(frozen=True)
class SubmittedPdf:
    """The PDF a case analysis was made from."""

    name: str
    content: bytes


def field_label(field: str) -> str:
    """Return a submitted field's name as the moderation page shows it."""
    return field.replace("_", " ").title()


def category_for_slug(slug: str) -> ModerationCategory:
    """Return the moderation category for a URL slug.

    Raises:
        UnknownCategoryError: the slug names no moderation category.
    """
    category = _CATEGORIES_BY_SLUG.get(slug)
    if category is None:
        raise UnknownCategoryError(f"Invalid category: {slug}")
    return category


def nocodb_from_config() -> NocoDBService:
    """Build a NocoDB client from application settings."""
    if not config.NOCODB_BASE_URL or not config.NOCODB_API_TOKEN:
        raise ValueError("NocoDB API credentials not configured")
    return NocoDBService(base_url=config.NOCODB_BASE_URL, api_token=config.NOCODB_API_TOKEN)


def wake_nocodb() -> None:
    """Start NocoDB ahead of a comparison or approval, which would otherwise wait for it.

    Missing settings or an unanswered request are only logged: the comparison or approval
    reports them, and its own request starts NocoDB too.
    """
    try:
        nocodb_from_config().wake()
    except (ValueError, requests.RequestException) as e:
        logger.warning("Could not wake NocoDB: %s", e)


class ModerationService:
    """Records one moderation decision per suggestion.

    A lock on the suggestion serializes decisions. Ordinary suggestions are inserted into
    the main database before the suggestions database commits the status. Retrying after
    a failed status commit can still duplicate those records.

    For case analyses we commit the reviewed fields before the NocoDB write. A pending
    operation blocks further decisions until we record the outcome or a moderator verifies
    it. A confirmed refusal releases the analysis for another attempt.
    """

    def __init__(
        self,
        suggestions: SuggestionService,
        analyses: CaseAnalysisStore,
        writer_factory: Callable[[], MainDBWriter] = MainDBWriter,
        nocodb_factory: Callable[[], NocoDBService] = nocodb_from_config,
    ) -> None:
        self._suggestions = suggestions
        self._analyses = analyses
        self._writer_factory = writer_factory
        self._nocodb_factory = nocodb_factory

    def approve(self, category: ModerationCategory, suggestion_id: int, moderator: str) -> SavedRecord:
        """Insert an undecided suggestion into CoLD and mark it approved.

        Submitted fields that CoLD has no place for, and additions that are not confirmed, are reported in
        `unsaved_fields` and noted on the suggestion.

        Raises:
            SuggestionNotFoundError: the suggestion does not exist.
            SuggestionAlreadyModeratedError: the suggestion already has a decision.
            AnalysisUnfinishedError: the case analysis is not finished.
            SuggestedEditError: the suggestion edits an existing record.
        """
        if category.target_table is None:
            return self.create_court_decision(suggestion_id, None, moderator)
        with self._suggestions.lock_for_moderation(category.table, suggestion_id) as session:
            item = self._suggestions.get_suggestion_by_id(category.table, suggestion_id, session=session)
            if item is None:
                raise RuntimeError(f"Locked suggestion {suggestion_id} could not be read")
            saved = self._insert_into_target(category, category.target_table, item.get("payload") or {})
            self._suggestions.mark_status(
                category.table,
                suggestion_id,
                "approved",
                moderator,
                note=f"Not saved: {', '.join(saved.unsaved_fields)}" if saved.unsaved_fields else None,
                merged_id=saved.record_id,
                session=session,
            )
        return saved

    def _analysis(self, suggestion_id: int) -> dict[str, Any]:
        item = self._analyses.get(suggestion_id)
        if item is None:
            raise SuggestionNotFoundError(f"Suggestion {suggestion_id} not found in {CASE_ANALYZER.table}")
        return item

    def read_submitted_pdf(self, suggestion_id: int) -> SubmittedPdf:
        """Return the PDF a case analysis was made from.

        Raises:
            SuggestionNotFoundError: the suggestion does not exist.
            SubmittedPdfMissingError: the analysis has no PDF.
        """
        pdf_url, file_name = submitted_pdf(self._analysis(suggestion_id))
        if not pdf_url:
            raise SubmittedPdfMissingError
        return SubmittedPdf(pdf_file_name(pdf_url, file_name), download_blob_with_managed_identity(pdf_url))

    def preview_court_decision(self, suggestion_id: int) -> ProposedCourtDecision:
        """Return the court decision that approving a case analysis would create, without creating it.

        Raises:
            SuggestionNotFoundError: the suggestion does not exist.
        """
        return propose_court_decision(self._analysis(suggestion_id))

    def create_court_decision(self, suggestion_id: int, selection: FieldSelection | None, moderator: str) -> SavedRecord:
        """Create a court decision with chosen fields of an undecided case analysis and mark it approved.

        The general approval endpoint publishes all fields. The insert is never retried, so NocoDB
        has to answer first: one lost to a slow start would lock the analysis until it is checked.
        Save the record ID before adding the jurisdiction and PDF so even a failed final commit
        leaves a record to check.

        Raises:
            SuggestionNotFoundError: the suggestion does not exist.
            SuggestionAlreadyModeratedError: the suggestion already has a decision.
            AnalysisUnfinishedError: the case analysis is not finished.
            AnalysisChangedError: the analysis changed since the moderator chose the fields.
            NocoDBUnavailableError: NocoDB does not answer, and nothing was sent to it.
        """
        operation_id = str(uuid4())
        with self._analyses.lock_for_decision(suggestion_id) as analysis:
            decision = propose_court_decision(analysis.item)
            if selection is not None:
                decision = decision.select(selection)
            nocodb = self._nocodb_factory()
            try:
                nocodb.wake()
            except requests.RequestException as exc:
                raise NocoDBUnavailableError from exc
            pending = {
                "kind": "create",
                "operation_id": operation_id,
                "moderator": moderator,
                "started_at": datetime.now(UTC).isoformat(),
                "fields": decision.fields,
                "record_id": None,
            }
            analysis.save_data({**analysis.item["data"], "pending_court_decision": pending})

        refusal = None
        with self._resume_operation(suggestion_id, operation_id, "create") as (analysis, data, pending):
            try:
                record_id = insert_court_decision(nocodb, decision)
            except requests.HTTPError as exc:
                if exc.response is None or not 400 <= exc.response.status_code < 500:
                    raise
                refusal = exc
                del data["pending_court_decision"]
            else:
                pending["record_id"] = record_id
            analysis.save_data(data)
        if refusal is not None:
            raise CreationRefusedError from refusal

        with self._resume_operation(suggestion_id, operation_id, "create") as (analysis, data, pending):
            created = add_jurisdiction_and_pdf(nocodb, decision, pending["record_id"])
            note = (
                CASE_ANALYZER_APPROVAL_NOTE
                if selection is None
                else f"Created a court decision with: {', '.join(selection.fields)}"
            )
            if created.unsaved_fields:
                note += f"; could not confirm: {', '.join(created.unsaved_fields)}"
            del data["pending_court_decision"]
            analysis.save_data(data)
            analysis.record_decision("approved", moderator, note=note, merged_id=created.record_id)
        return created

    def reconcile_creation(self, suggestion_id: int, operation_id: str, record_id: int | None, moderator: str) -> None:
        """Record a moderator's check without repeating the insert, link or upload.

        NocoDB has to agree: an entered record must hold the reviewed text, and a record whose ID was
        saved must be gone before the analysis returns to review.

        Raises:
            StaleReconciliationError: `operation_id` or `record_id` does not belong to the interrupted creation.
            CreationVerificationError: NocoDB does not confirm the entered record.
            CreatedRecordExistsError: the record reported as absent is still in NocoDB.
        """
        with self._resume_operation(suggestion_id, operation_id, "create") as (analysis, data, pending):
            created_id = pending["record_id"]
            if created_id is not None and record_id not in (None, created_id):
                raise StaleReconciliationError
            try:
                if created_id is None and record_id is not None:
                    if not holds_created_text(self._nocodb_factory(), record_id, pending["fields"]):
                        raise CreationVerificationError
                elif created_id is not None and record_id is None and court_decision_exists(self._nocodb_factory(), created_id):
                    raise CreatedRecordExistsError(created_id)
            except requests.RequestException as exc:
                raise CreationVerificationError from exc
            data.setdefault("reconciled_court_decisions", []).append(
                {**pending, "verified_by": moderator, "verified_record_id": record_id}
            )
            del data["pending_court_decision"]
            analysis.save_data(data)
            if record_id is not None:
                analysis.record_decision(
                    "approved", moderator, note=f"Verified creation of court decision record {record_id}", merged_id=record_id
                )

    def find_same_date_decisions(self, suggestion_id: int) -> SameDateDecisions:
        """Return the existing court decisions with the jurisdiction and judgment date of a case analysis.

        Raises:
            SuggestionNotFoundError: the suggestion does not exist.
        """
        decision = propose_court_decision(self._analysis(suggestion_id))
        return find_same_date_decisions(decision.jurisdiction, decision.values.get(DATE_FIELD))

    def compare_with_court_decision(self, suggestion_id: int, cold_id: str) -> CourtDecisionComparison:
        """Return how a case analysis differs from an existing court decision, without changing either.

        Raises:
            SuggestionNotFoundError: the suggestion does not exist.
            CourtDecisionNotFoundError: no court decision has `cold_id`.
            CourtDecisionAmbiguousError: several court decisions have `cold_id`.
        """
        return self._updater().compare(self._analysis(suggestion_id), cold_id)

    def update_court_decision(
        self,
        suggestion_id: int,
        cold_id: str,
        fields: Sequence[str],
        version: str,
        moderator: str,
    ) -> CourtDecisionUpdate:
        """Write chosen fields of an undecided case analysis to an existing court decision and mark it approved.

        The replaced values are kept on the suggestion, so an overwritten text can be restored.

        Raises:
            SuggestionNotFoundError: the suggestion does not exist.
            SuggestionAlreadyModeratedError: the suggestion already has a decision.
            AnalysisUnfinishedError: the case analysis is not finished.
            CourtDecisionNotFoundError: no court decision has `cold_id`.
            CourtDecisionAmbiguousError: several court decisions have `cold_id`.
            CourtDecisionChangedError: the record changed since `version`.
            CourtDecisionNotWrittenError: none of the chosen fields could be written.
            WriteOutcomeUnknownError: a field may or may not have been written; the update
                stays open until a moderator reconciles it.
        """
        updater = self._updater()
        operation_id = str(uuid4())
        with self._analyses.lock_for_decision(suggestion_id) as analysis:
            comparison = updater.compare(analysis.item, cold_id)
            chosen = comparison.select(fields, version)
            data = dict(analysis.item["data"])
            data["pending_court_decision"] = {
                "kind": "update",
                "operation_id": operation_id,
                "record_id": comparison.record_id,
                "cold_id": cold_id,
                "moderator": moderator,
                "changes": [asdict(change) for change in chosen],
            }
            analysis.save_data(data)

        outcome: CourtDecisionUpdate | Exception
        with self._resume_operation(suggestion_id, operation_id, "update") as (analysis, data, pending):
            item = analysis.item
            analysis.lock_court_decision(pending["record_id"])
            try:
                outcome = updater.update(item, updater.compare(item, cold_id), fields, version)
            except NOTHING_WRITTEN_ERRORS as exc:
                outcome = exc
                del data["pending_court_decision"]
                analysis.save_data(data)
            else:
                self._finish_update(analysis, data, outcome, moderator)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    @contextmanager
    def _resume_operation(
        self, suggestion_id: int, operation_id: str, kind: Literal["create", "update"]
    ) -> Generator[tuple[LockedAnalysis, dict[str, Any], dict[str, Any]]]:
        """Resume only the operation that was reviewed, under the same lock as a new decision.

        Older interrupted updates have no kind. A creation must never be cleared by the
        update recovery action, which knows nothing about a newly created record.
        """
        with self._analyses.lock_for_decision(suggestion_id, resume_operation=True) as analysis:
            data = dict(analysis.item["data"])
            pending = data.get("pending_court_decision")
            if not pending or pending["operation_id"] != operation_id or pending.get("kind", "update") != kind:
                raise StaleReconciliationError
            yield analysis, data, pending

    def reconcile_court_decision(
        self, suggestion_id: int, operation_id: str, saved_fields: Sequence[str], moderator: str
    ) -> None:
        """Record the fields a moderator verified in NocoDB after an interrupted write, without replaying it.

        Raises:
            StaleReconciliationError: `operation_id` or a field is not part of the interrupted update.
        """
        with self._resume_operation(suggestion_id, operation_id, "update") as (analysis, data, pending):
            changes = {change["field"]: change["current"] for change in pending["changes"]}
            if not set(saved_fields) <= changes.keys():
                raise StaleReconciliationError
            cold_id = pending["cold_id"]
            if JURISDICTIONS_FIELD in saved_fields:
                cold_id = current_cold_id(pending["record_id"], cold_id)
            update = CourtDecisionUpdate(
                pending["record_id"],
                cold_id,
                list(dict.fromkeys(saved_fields)),
                {name: changes[name] for name in saved_fields},
                [name for name in changes if name not in saved_fields],
            )
            data.setdefault("reconciled_court_decisions", []).append(
                {**pending, "verified_by": moderator, "saved_fields": update.updated_fields}
            )
            self._finish_update(analysis, data, update, moderator)

    @staticmethod
    def _finish_update(analysis: LockedAnalysis, data: dict[str, Any], update: CourtDecisionUpdate, moderator: str) -> None:
        del data["pending_court_decision"]
        if update.updated_fields:
            data["updated_court_decision"] = {
                "cold_id": update.cold_id,
                "previous_values": update.previous_values,
                "failed_fields": update.failed_fields,
            }
        analysis.save_data(data)
        if update.updated_fields:
            analysis.record_decision(
                "approved",
                moderator,
                note=f"Updated existing court decision {update.cold_id}: {', '.join(update.updated_fields)}",
                merged_id=update.record_id,
            )

    def _updater(self) -> CourtDecisionUpdater:
        return CourtDecisionUpdater(self._nocodb_factory())

    def reject(self, category: ModerationCategory, suggestion_id: int, moderator: str) -> None:
        """Mark an undecided suggestion as rejected.

        Raises:
            SuggestionNotFoundError: the suggestion does not exist.
            SuggestionAlreadyModeratedError: the suggestion already has a decision.
            AnalysisUnfinishedError: the case analysis is not finished.
        """
        if category.target_table is None:
            with self._analyses.lock_for_decision(suggestion_id) as analysis:
                analysis.record_decision("rejected", moderator)
            return
        with self._suggestions.lock_for_moderation(category.table, suggestion_id) as session:
            self._suggestions.mark_status(category.table, suggestion_id, "rejected", moderator, session=session)

    def _insert_into_target(self, category: ModerationCategory, target_table: str, payload: dict[str, Any]) -> SavedRecord:
        if payload.get("edit_entity_id"):
            raise SuggestedEditError(str(payload["edit_entity_id"]))
        record = {key: value for key, value in payload.items() if key not in RESERVED_PAYLOAD_FIELDS}
        category.normalize_record(record)
        writer = self._writer_factory()
        links = {key: record.pop(key) for key in (*JURISDICTION_PAYLOAD_KEYS, *THEME_PAYLOAD_KEYS) if key in record}
        inserted = writer.insert_record(target_table, record)
        unsaved = [field_label(key) for key in inserted.unsaved_fields]
        for key, value in links.items():
            link = writer.link_themes if key in THEME_PAYLOAD_KEYS else writer.link_jurisdictions
            try:
                unlinked = link(target_table, inserted.record_id, value)
            except Exception as e:
                unlinked = submitted_names(value)
                logger.warning(
                    "Failed to link %s '%s' for %s record %s: %s",
                    key,
                    value,
                    target_table,
                    inserted.record_id,
                    str(e),
                    exc_info=True,
                )
            if unlinked:
                unsaved.append(f"{field_label(key)} ({', '.join(unlinked)})")
        return SavedRecord(inserted.record_id, unsaved)
