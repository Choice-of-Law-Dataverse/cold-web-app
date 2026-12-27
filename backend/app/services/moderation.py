"""Moderation decisions on submitted suggestions: approve into CoLD, or reject."""

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

import requests

from app.config import config
from app.services.court_decision_update import (
    CourtDecisionComparison,
    CourtDecisionUpdate,
    CourtDecisionUpdater,
    find_court_decision_id,
)
from app.services.moderation_writer import MainDBWriter
from app.services.nocodb import NocoDBService
from app.services.suggestion_approval import approve_case_analyzer, normalize_domestic_instruments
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

CASE_ANALYZER_APPROVAL_NOTE = "Automatically inserted into Court_Decisions table via NocoDB API"


class UnknownCategoryError(LookupError):
    """Raised when a slug names no moderation category."""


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

    Each decision holds a lock on the suggestion row from the undecided check until the
    status is written, so concurrent decisions cannot both succeed, and a failure before
    the CoLD write leaves the suggestion undecided for a retry.

    The CoLD record is written to the main database (or NocoDB) and committed there
    before the suggestions database commits the status; the two cannot share a
    transaction. If that final status commit fails, the CoLD record remains while the
    suggestion stays undecided, and approving it again inserts a second record.
    Updating an existing record has no such risk: comparing again shows only what is still missing.
    """

    def __init__(
        self,
        suggestions: SuggestionService,
        writer_factory: Callable[[], MainDBWriter] = MainDBWriter,
        nocodb_factory: Callable[[], NocoDBService] = nocodb_from_config,
        find_record_id: Callable[[str], int | None] = find_court_decision_id,
    ) -> None:
        self._suggestions = suggestions
        self._writer_factory = writer_factory
        self._nocodb_factory = nocodb_factory
        self._find_record_id = find_record_id

    def approve(self, category: ModerationCategory, suggestion_id: int, moderator: str) -> int:
        """Insert an undecided suggestion into CoLD, mark it approved and return the new record id.

        Raises:
            SuggestionNotFoundError: the suggestion does not exist.
            SuggestionAlreadyModeratedError: the suggestion already has a decision.
        """
        with self._suggestions.lock_for_moderation(category.table, suggestion_id) as session:
            item = self._suggestions.get_suggestion_by_id(category.table, suggestion_id, session=session)
            if item is None:
                raise RuntimeError(f"Locked suggestion {suggestion_id} could not be read")
            if category.target_table is None:
                merged_id = approve_case_analyzer(
                    self._suggestions,
                    self._writer_factory(),
                    self._nocodb_factory(),
                    item,
                    session=session,
                )
                note = CASE_ANALYZER_APPROVAL_NOTE
            else:
                merged_id = self._insert_into_target(category, category.target_table, item.get("payload") or {})
                note = ""
            self._suggestions.mark_status(
                category.table,
                suggestion_id,
                "approved",
                moderator,
                note=note,
                merged_id=merged_id,
                session=session,
            )
        return merged_id

    def compare_with_court_decision(self, suggestion_id: int, cold_id: str) -> CourtDecisionComparison:
        """Return how a case analysis differs from an existing court decision, without changing either.

        Raises:
            SuggestionNotFoundError: the suggestion does not exist.
            CourtDecisionNotFoundError: no court decision has `cold_id`.
        """
        item = self._suggestions.get_suggestion_by_id(CASE_ANALYZER.table, suggestion_id)
        if item is None:
            raise SuggestionNotFoundError(f"Suggestion {suggestion_id} not found in {CASE_ANALYZER.table}")
        return self._updater().compare(item, cold_id)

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
            CourtDecisionNotFoundError: no court decision has `cold_id`.
            CourtDecisionChangedError: the record changed since `version`.
        """
        table = CASE_ANALYZER.table
        with self._suggestions.lock_for_moderation(table, suggestion_id) as session:
            item = self._suggestions.get_suggestion_by_id(table, suggestion_id, session=session)
            if item is None:
                raise RuntimeError(f"Locked suggestion {suggestion_id} could not be read")
            update = self._updater().update(item, cold_id, fields, version)
            self._suggestions.update_payload(
                table,
                suggestion_id,
                {"updated_court_decision": {"cold_id": cold_id, "previous_values": update.previous_values}},
                session=session,
            )
            self._suggestions.mark_status(
                table,
                suggestion_id,
                "approved",
                moderator,
                note=f"Updated existing court decision {cold_id}: {', '.join(update.updated_fields)}",
                merged_id=update.record_id,
                session=session,
            )
        return update

    def _updater(self) -> CourtDecisionUpdater:
        return CourtDecisionUpdater(self._writer_factory(), self._nocodb_factory(), self._find_record_id)

    def reject(self, category: ModerationCategory, suggestion_id: int, moderator: str) -> None:
        """Mark an undecided suggestion as rejected.

        Raises:
            SuggestionNotFoundError: the suggestion does not exist.
            SuggestionAlreadyModeratedError: the suggestion already has a decision.
        """
        with self._suggestions.lock_for_moderation(category.table, suggestion_id) as session:
            self._suggestions.mark_status(category.table, suggestion_id, "rejected", moderator, note="", session=session)

    def _insert_into_target(self, category: ModerationCategory, target_table: str, payload: dict[str, Any]) -> int:
        record = {key: value for key, value in payload.items() if key not in RESERVED_PAYLOAD_FIELDS}
        category.normalize_record(record)
        writer = self._writer_factory()
        merged_id = writer.insert_record(target_table, record)
        for key in ("jurisdiction", "jurisdiction_link"):
            if record.get(key):
                try:
                    writer.link_jurisdictions(target_table, merged_id, record[key])
                except Exception as e:
                    logger.warning(
                        "Failed to link jurisdiction '%s' for %s record %s: %s",
                        record[key],
                        target_table,
                        merged_id,
                        str(e),
                        exc_info=True,
                    )
        return merged_id
