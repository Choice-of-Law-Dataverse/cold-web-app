"""Tests for updating an existing court decision with a case analysis."""

import asyncio
import re
from collections.abc import Callable, Generator, Sequence
from contextlib import contextmanager
from typing import Any, override
from unittest.mock import MagicMock, patch

import pytest
import requests
from fastapi import BackgroundTasks, HTTPException
from fastapi.routing import APIRoute
from sqlalchemy.exc import OperationalError

from app.auth import require_editor_or_admin
from app.routes.suggestions import (
    compare_with_court_decision,
    find_decisions_for_moderation,
    find_same_date_decisions,
    get_suggestion_detail,
    list_pending_suggestions,
    open_submitted_pdf,
    reconcile_court_decision,
    router,
    update_court_decision,
)
from app.schemas.suggestions import CourtDecisionUpdateRequest
from app.services import moderation, suggestion_approval
from app.services.case_analysis_store import PendingDecisionUpdateError
from app.services.court_decision_update import (
    NUMBER_SEPARATORS,
    CourtDecisionAmbiguousError,
    CourtDecisionChangedError,
    CourtDecisionComparison,
    CourtDecisionNotFoundError,
    CourtDecisionNotWrittenError,
    CourtDecisionUpdate,
    FieldChange,
    case_number_pattern,
)
from app.services.database import Database
from app.services.moderation import ModerationService, StaleReconciliationError, wake_nocodb
from app.services.nocodb import NocoDBService, WriteOutcomeUnknownError
from app.services.proposed_court_decision import StructuredDataError
from app.services.suggestions import SuggestionAlreadyModeratedError, SuggestionNotFoundError, SuggestionService

MODERATOR = "editor@cold.global"
COLD_ID = "CD-AUS-12"
RECORD_ID = 1048
VERSION = "2026-01-01 00:00:00+00:00"
UNCONFIRMED = WriteOutcomeUnknownError("NocoDB did not confirm whether the change was saved")


class FakeDecisionViews:
    """Answers the CoLD ID lookups: the records an ID has, and the ID a record has now."""

    def __init__(self) -> None:
        self.record_ids = [RECORD_ID]
        self.cold_id_now: str | None = COLD_ID
        self.unavailable = False

    def execute_query(self, query: str, params: dict[str, Any]) -> list[dict[str, Any]]:
        if "record_id" in params:
            assert params["record_id"] == RECORD_ID
            if self.unavailable:
                raise OperationalError(query, params, Exception("unavailable"))
            return [{"cold_id": self.cold_id_now}]
        return [{"id": record_id} for record_id in self.record_ids] if params["cold_id"] == COLD_ID else []


@pytest.fixture(autouse=True)
def views(monkeypatch: pytest.MonkeyPatch) -> FakeDecisionViews:
    fake = FakeDecisionViews()

    def execute_query(_: Database, query: str, params: dict[str, Any]) -> list[dict[str, Any]]:
        return fake.execute_query(query, params)

    monkeypatch.setattr(Database, "execute_query", execute_query)
    return fake


class FakeNocoDB:
    """Holds one court decision and records what is sent to it."""

    def __init__(self, **values: Any) -> None:
        self.row: dict[str, Any] = {
            "Id": RECORD_ID,
            "UpdatedAt": VERSION,
            "Case Citation": "Home Ice Cream v McNabb [2018] FCA 1033",
            "Abstract": None,
            "Court's Position": "Curated position.",
            "Internal Notes": "AI Model: gpt-test",
            "Jurisdictions": ["Australia"],
            "Official Source (PDF)": [{"title": "original.pdf"}],
            **values,
        }
        self.updates: list[tuple[int, dict[str, Any]]] = []
        self.links: list[dict[str, Any]] = []
        self.uploads: list[str] = []
        self.jurisdiction_ids = [5]
        self.read_error: Exception | None = None
        self.text_error: Exception | None = None
        self.link_error: Exception | None = None
        self.upload_error: Exception | None = None

    def get_row(self, table_id: str, record_id: str, fields: Sequence[str]) -> dict[str, Any]:
        assert record_id == str(RECORD_ID)
        if self.read_error:
            raise self.read_error
        return {field: self.row[field] for field in fields if field in self.row}

    def update_row(self, table_id: str, record_id: int, data: dict[str, Any]) -> dict[str, Any]:
        if self.text_error:
            raise self.text_error
        self.updates.append((record_id, data))
        return {"Id": record_id}

    def create_row(self, table_id: str, data: dict[str, Any]) -> dict[str, Any]:
        raise AssertionError("an update must not create a record")

    def list_jurisdictions(self, name: str) -> list[int]:
        return self.jurisdiction_ids

    def link_records(self, **kwargs: Any) -> None:
        if self.link_error:
            raise self.link_error
        self.links.append(kwargs)

    def upload_file(self, **kwargs: Any) -> None:
        if self.upload_error:
            raise self.upload_error
        self.uploads.append(kwargs["filename"])


class FakeAnalysis:
    """The locked case analysis a decision changes."""

    def __init__(self, analyses: FakeAnalyses, item: dict[str, Any]) -> None:
        self._analyses = analyses
        self.item = item

    def save_data(self, data: dict[str, Any]) -> None:
        self._analyses.stored = data

    def record_decision(self, status: str, moderator: str, **details: Any) -> None:
        self._analyses.marked = {"status": status, "moderator": moderator, **details}

    def lock_court_decision(self, record_id: int) -> None:
        self._analyses.lock_court_decision(record_id)


class FakeAnalyses:
    """Holds one case analysis and records the decision made on it."""

    def __init__(self, decided: str | None = None) -> None:
        self.decided = decided
        self.stored: dict[str, Any] = {}
        self.marked: dict[str, Any] | None = None
        self.committed = False
        self.abstract = "New abstract."
        self.decision_date: str | None = None
        self.opinions: dict[str, Any] = {}
        self.locked: list[int] = []
        self.fail_final_commit = False

    @contextmanager
    def lock_for_decision(self, analysis_id: int, *, resume_operation: bool = False) -> Generator[FakeAnalysis]:
        item = self.get(analysis_id)
        if item is None:
            raise SuggestionNotFoundError(str(analysis_id))
        if self.decided is not None:
            raise SuggestionAlreadyModeratedError(self.decided)
        if not resume_operation and self.stored.get("pending_court_decision"):
            raise PendingDecisionUpdateError
        previous = self.stored
        yield FakeAnalysis(self, item)
        if resume_operation and self.fail_final_commit:
            self.stored = previous
            self.marked = None
            raise RuntimeError("commit failed")
        self.committed = True

    def lock_court_decision(self, record_id: int) -> None:
        assert self.committed
        self.locked.append(record_id)

    def get(self, analysis_id: int) -> dict[str, Any] | None:
        if analysis_id != 1:
            return None
        return {
            "id": 1,
            "model": "gpt-test",
            "data": {"file_name": "decision.pdf", "pdf_url": "https://blob.example/decision.pdf", **self.stored},
            "submitted_data": {
                "abstract": self.abstract,
                "courts_position": "Generated position.",
                "jurisdiction": "Australia",
                "decision_date": self.decision_date,
                **self.opinions,
            },
        }


@pytest.fixture(autouse=True)
def submitted_pdf_content(monkeypatch: pytest.MonkeyPatch) -> None:
    def download(url: str) -> bytes:
        assert url == "https://blob.example/decision.pdf"
        return b"%PDF"

    for module in (suggestion_approval, moderation):
        monkeypatch.setattr(module, "download_blob_with_managed_identity", download)


def _moderation(nocodb: FakeNocoDB, analyses: FakeAnalyses | None = None) -> ModerationService:
    return ModerationService(
        SuggestionService(),
        analyses or FakeAnalyses(),  # type: ignore[arg-type]
        nocodb_factory=lambda: nocodb,  # type: ignore[arg-type, return-value]
    )


def _version(nocodb: FakeNocoDB) -> str:
    return _moderation(nocodb).compare_with_court_decision(1, COLD_ID).version


class TestCompare:
    def test_lists_only_fields_that_would_change(self) -> None:
        nocodb = FakeNocoDB()

        comparison = _moderation(nocodb).compare_with_court_decision(1, COLD_ID)

        assert comparison.version == _version(nocodb)
        nocodb.row["UpdatedAt"] = "later"
        assert comparison.version != _version(nocodb)
        assert comparison.changes == [
            FieldChange("Abstract", None, "New abstract."),
            FieldChange("Court's Position", "Curated position.", "Generated position."),
        ]
        assert nocodb.updates == []

    def test_internal_notes_are_added_to(self) -> None:
        nocodb = FakeNocoDB(**{"Internal Notes": "Checked by hand."})

        changes = _moderation(nocodb).compare_with_court_decision(1, COLD_ID).changes

        assert FieldChange("Internal Notes", "Checked by hand.", "Checked by hand.\n\nAI Model: gpt-test") in changes

    def test_jurisdiction_and_pdf_are_offered_when_the_record_has_none(self) -> None:
        nocodb = FakeNocoDB(**{"Jurisdictions": [], "Official Source (PDF)": None})

        changes = _moderation(nocodb).compare_with_court_decision(1, COLD_ID).changes

        assert FieldChange("Jurisdictions", None, "Australia") in changes
        assert FieldChange("Official Source (PDF)", None, "decision.pdf") in changes

    def test_refuses_a_record_read_incompletely(self) -> None:
        nocodb = FakeNocoDB()
        del nocodb.row["Abstract"]

        with pytest.raises(RuntimeError, match="did not return Abstract"):
            _moderation(nocodb).compare_with_court_decision(1, COLD_ID)

    @pytest.mark.parametrize(
        ("current", "submitted", "proposed"),
        [
            (None, "2018-07-17", "2018-07-17"),
            (None, "17.07.2018", "2018-07-17"),
            ("2018-07-16", "17.07.2018", "2018-07-17"),
            ("2018-07-17", "17.07.2018", None),
            ("2018-07-17 00:00:00+00:00", "2018-07-17", None),
            (None, "2018", None),
            (None, "July 2018", None),
        ],
    )
    def test_judgment_date_is_offered_when_it_names_another_full_day(
        self, current: str | None, submitted: str, proposed: str | None
    ) -> None:
        nocodb = FakeNocoDB(**{"Date": "20.08.2018", "Date of Judgment": current})
        analyses = FakeAnalyses()
        analyses.decision_date = submitted

        changes = _moderation(nocodb, analyses).compare_with_court_decision(1, COLD_ID).changes

        expected = [] if proposed is None else [FieldChange("Date of Judgment", current, proposed)]
        assert [change for change in changes if "Date" in change.field] == expected

    @pytest.mark.parametrize(
        ("current", "submitted", "proposed"),
        [
            (None, "2018-07-17", "17.07.2018"),
            ("", "2018", "2018"),
            ("16.07.2018", "2018-07-17", None),
            ("2018", "2018-07-17", None),
        ],
    )
    def test_general_date_is_offered_only_when_the_record_has_none(
        self, current: str | None, submitted: str, proposed: str | None
    ) -> None:
        nocodb = FakeNocoDB(**{"Date": current, "Date of Judgment": "2018-07-17"})
        analyses = FakeAnalyses()
        analyses.decision_date = submitted

        changes = _moderation(nocodb, analyses).compare_with_court_decision(1, COLD_ID).changes

        expected = [] if proposed is None else [FieldChange("Date", None, proposed)]
        assert [change for change in changes if "Date" in change.field] == expected

    def test_refuses_a_cold_id_shared_by_several_records(self, views: FakeDecisionViews) -> None:
        views.record_ids = [RECORD_ID, 2000]

        with pytest.raises(CourtDecisionAmbiguousError, match=COLD_ID):
            _moderation(FakeNocoDB()).compare_with_court_decision(1, COLD_ID)

    def test_unknown_court_decision(self) -> None:
        with pytest.raises(CourtDecisionNotFoundError):
            _moderation(FakeNocoDB()).compare_with_court_decision(1, "CD-AUS-999")

    def test_unknown_suggestion(self) -> None:
        with pytest.raises(SuggestionNotFoundError):
            _moderation(FakeNocoDB()).compare_with_court_decision(404, COLD_ID)


class TestUpdate:
    def test_writes_only_the_chosen_fields_and_approves(self) -> None:
        nocodb = FakeNocoDB()
        analyses = FakeAnalyses()

        _moderation(nocodb, analyses).update_court_decision(1, COLD_ID, ["Abstract"], _version(nocodb), MODERATOR)

        assert analyses.locked == [RECORD_ID]
        assert nocodb.updates == [(RECORD_ID, {"Abstract": "New abstract."})]
        assert (nocodb.links, nocodb.uploads) == ([], [])
        assert analyses.marked == {
            "status": "approved",
            "moderator": MODERATOR,
            "note": f"Updated existing court decision {COLD_ID}: Abstract",
            "merged_id": RECORD_ID,
        }
        assert analyses.committed

    def test_keeps_the_values_it_replaces(self) -> None:
        analyses = FakeAnalyses()

        nocodb = FakeNocoDB()
        _moderation(nocodb, analyses).update_court_decision(1, COLD_ID, ["Court's Position"], _version(nocodb), MODERATOR)

        assert "pending_court_decision" not in analyses.stored
        assert analyses.stored["updated_court_decision"] == {
            "cold_id": COLD_ID,
            "previous_values": {"Court's Position": "Curated position."},
            "failed_fields": [],
        }

    def test_changed_submission_cannot_publish_unreviewed_text(self) -> None:
        nocodb = FakeNocoDB()
        analyses = FakeAnalyses()
        service = _moderation(nocodb, analyses)
        version = service.compare_with_court_decision(1, COLD_ID).version
        analyses.abstract = "Edited after comparison"
        with pytest.raises(CourtDecisionChangedError):
            service.update_court_decision(1, COLD_ID, ["Abstract"], version, MODERATOR)
        assert not nocodb.updates
        assert not analyses.stored

    def test_rechecks_after_taking_target_lock(self) -> None:
        nocodb = FakeNocoDB()

        class ConcurrentEdit(FakeAnalyses):
            @override
            def lock_court_decision(self, record_id: int) -> None:
                super().lock_court_decision(record_id)
                nocodb.row["Abstract"] = "Saved by another moderator"

        analyses = ConcurrentEdit()
        with pytest.raises(CourtDecisionChangedError):
            _moderation(nocodb, analyses).update_court_decision(1, COLD_ID, ["Abstract"], _version(nocodb), MODERATOR)
        assert not nocodb.updates
        assert "pending_court_decision" not in analyses.stored

    @pytest.mark.parametrize("verified", [[], ["Court's Position"]])
    def test_reconciles_interrupted_commit_without_replaying(self, verified: list[str]) -> None:
        nocodb = FakeNocoDB()
        analyses = FakeAnalyses()
        analyses.fail_final_commit = True
        service = _moderation(nocodb, analyses)
        version = _version(nocodb)
        with pytest.raises(RuntimeError, match="commit failed"):
            service.update_court_decision(1, COLD_ID, ["Court's Position"], version, MODERATOR)
        pending = analyses.stored["pending_court_decision"]
        assert pending["changes"][0]["current"] == "Curated position."
        analyses.fail_final_commit = False
        with pytest.raises(PendingDecisionUpdateError):
            service.update_court_decision(1, COLD_ID, ["Court's Position"], version, MODERATOR)
        with pytest.raises(StaleReconciliationError):
            service.reconcile_court_decision(1, "stale", verified, MODERATOR)
        with pytest.raises(StaleReconciliationError):
            service.reconcile_court_decision(1, pending["operation_id"], ["Abstract"], MODERATOR)
        service.reconcile_court_decision(1, pending["operation_id"], verified, MODERATOR)
        assert len(nocodb.updates) == 1
        assert "pending_court_decision" not in analyses.stored
        assert analyses.stored["reconciled_court_decisions"][0]["saved_fields"] == verified
        assert bool(analyses.marked) == bool(verified)

    def test_adds_missing_jurisdiction_and_pdf(self) -> None:
        nocodb = FakeNocoDB(**{"Jurisdictions": [], "Official Source (PDF)": None})

        update = _moderation(nocodb).update_court_decision(
            1, COLD_ID, ["Jurisdictions", "Official Source (PDF)"], _version(nocodb), MODERATOR
        )

        assert update.failed_fields == []
        assert nocodb.updates == []
        assert nocodb.links[0]["record_id"] == RECORD_ID
        assert nocodb.links[0]["linked_record_ids"] == [5]
        assert nocodb.uploads == ["decision.pdf"]

    def test_reports_what_could_not_be_added(self) -> None:
        nocodb = FakeNocoDB(Jurisdictions=[])
        nocodb.jurisdiction_ids = []
        analyses = FakeAnalyses()

        update = _moderation(nocodb, analyses).update_court_decision(
            1, COLD_ID, ["Abstract", "Jurisdictions"], _version(nocodb), MODERATOR
        )

        assert update.updated_fields == ["Abstract"]
        assert update.failed_fields == ["Jurisdictions"]
        assert analyses.committed

    def test_records_no_decision_when_nothing_was_written(self) -> None:
        nocodb = FakeNocoDB(Jurisdictions=[])
        nocodb.jurisdiction_ids = []
        analyses = FakeAnalyses()

        with pytest.raises(CourtDecisionNotWrittenError, match="could not be added: Jurisdictions"):
            _moderation(nocodb, analyses).update_court_decision(1, COLD_ID, ["Jurisdictions"], _version(nocodb), MODERATOR)

        assert analyses.marked is None
        assert "pending_court_decision" not in analyses.stored

    def test_a_refused_write_can_be_retried(self) -> None:
        nocodb = FakeNocoDB()
        analyses = FakeAnalyses()
        service = _moderation(nocodb, analyses)
        version = _version(nocodb)
        nocodb.text_error = requests.HTTPError("422")

        with pytest.raises(requests.HTTPError):
            service.update_court_decision(1, COLD_ID, ["Abstract"], version, MODERATOR)
        assert "pending_court_decision" not in analyses.stored

        nocodb.text_error = None
        assert service.update_court_decision(1, COLD_ID, ["Abstract"], version, MODERATOR).updated_fields == ["Abstract"]

    def test_a_failed_second_read_can_be_retried(self) -> None:
        nocodb = FakeNocoDB()

        class UnreadableAfterLock(FakeAnalyses):
            @override
            def lock_court_decision(self, record_id: int) -> None:
                super().lock_court_decision(record_id)
                nocodb.read_error = requests.ReadTimeout("no answer")

        analyses = UnreadableAfterLock()
        with pytest.raises(requests.ReadTimeout):
            _moderation(nocodb, analyses).update_court_decision(1, COLD_ID, ["Abstract"], _version(nocodb), MODERATOR)

        assert nocodb.updates == []
        assert "pending_court_decision" not in analyses.stored

    @pytest.mark.parametrize(
        ("unconfirmed", "field"),
        [("text_error", "Abstract"), ("link_error", "Jurisdictions"), ("upload_error", "Official Source (PDF)")],
    )
    def test_an_unconfirmed_write_waits_for_a_moderator(self, unconfirmed: str, field: str) -> None:
        nocodb = FakeNocoDB(**{"Jurisdictions": [], "Official Source (PDF)": None})
        setattr(nocodb, unconfirmed, UNCONFIRMED)
        analyses = FakeAnalyses()

        with pytest.raises(WriteOutcomeUnknownError):
            _moderation(nocodb, analyses).update_court_decision(1, COLD_ID, [field], _version(nocodb), MODERATOR)

        assert analyses.marked is None
        assert [change["field"] for change in analyses.stored["pending_court_decision"]["changes"]] == [field]

    def test_reports_the_cold_id_a_new_jurisdiction_gives(self, views: FakeDecisionViews) -> None:
        nocodb = FakeNocoDB(Jurisdictions=[])
        analyses = FakeAnalyses()
        views.cold_id_now = "CD-CHE-12"

        update = _moderation(nocodb, analyses).update_court_decision(1, COLD_ID, ["Jurisdictions"], _version(nocodb), MODERATOR)

        assert update.cold_id == "CD-CHE-12"
        assert analyses.stored["updated_court_decision"]["cold_id"] == "CD-CHE-12"
        assert analyses.marked is not None
        assert analyses.marked["note"] == "Updated existing court decision CD-CHE-12: Jurisdictions"

    def test_a_reconciled_jurisdiction_records_the_new_cold_id(self, views: FakeDecisionViews) -> None:
        nocodb = FakeNocoDB(Jurisdictions=[])
        nocodb.link_error = UNCONFIRMED
        analyses = FakeAnalyses()
        service = _moderation(nocodb, analyses)
        with pytest.raises(WriteOutcomeUnknownError):
            service.update_court_decision(1, COLD_ID, ["Jurisdictions"], _version(nocodb), MODERATOR)
        views.cold_id_now = "CD-CHE-12"

        operation_id = analyses.stored["pending_court_decision"]["operation_id"]
        service.reconcile_court_decision(1, operation_id, ["Jurisdictions"], MODERATOR)

        assert analyses.stored["updated_court_decision"]["cold_id"] == "CD-CHE-12"

    def test_a_saved_update_survives_an_unreadable_cold_id(self, views: FakeDecisionViews) -> None:
        nocodb = FakeNocoDB(Jurisdictions=[])
        analyses = FakeAnalyses()
        views.unavailable = True

        update = _moderation(nocodb, analyses).update_court_decision(1, COLD_ID, ["Jurisdictions"], _version(nocodb), MODERATOR)

        assert update.cold_id == COLD_ID
        assert analyses.marked is not None

    @pytest.mark.parametrize(
        ("fields", "version"),
        [(["Abstract"], "2025-12-31 00:00:00+00:00"), (["Abstract", "Case Rank"], VERSION)],
        ids=["record changed since comparison", "field the analysis would not change"],
    )
    def test_refuses_what_the_moderator_did_not_compare(self, fields: list[str], version: str) -> None:
        nocodb = FakeNocoDB()
        analyses = FakeAnalyses()

        original = _version(nocodb) if version == VERSION else version
        with pytest.raises(CourtDecisionChangedError):
            _moderation(nocodb, analyses).update_court_decision(1, COLD_ID, fields, original, MODERATOR)

        assert nocodb.updates == []
        assert not analyses.committed

    def test_refuses_a_decided_suggestion(self) -> None:
        nocodb = FakeNocoDB()

        with pytest.raises(SuggestionAlreadyModeratedError):
            _moderation(nocodb, FakeAnalyses(decided="approved")).update_court_decision(
                1, COLD_ID, ["Abstract"], VERSION, MODERATOR
            )

        assert nocodb.updates == []


class TestOpinions:
    """Obiter dicta and dissenting opinions are chosen separately and written into the Court's Position."""

    POSITION = "Court's Position"
    OBITER = "Court's Position (Obiter Dicta)"
    DISSENT = "Court's Position (Dissenting Opinions)"

    def _update(self, current: str | None, fields: list[str]) -> tuple[FakeNocoDB, FakeAnalyses]:
        nocodb = FakeNocoDB(**{self.POSITION: current})
        analyses = self._analyses()
        service = _moderation(nocodb, analyses)
        version = service.compare_with_court_decision(1, COLD_ID).version
        service.update_court_decision(1, COLD_ID, fields, version, MODERATOR)
        return nocodb, analyses

    @staticmethod
    def _analyses() -> FakeAnalyses:
        analyses = FakeAnalyses()
        analyses.opinions = {
            "obiter_dicta": "Aside.",
            "dissenting_opinions": "Dissent.",
            "raw_data": {"jurisdiction": {"legal_system_type": "Common-law jurisdiction"}},
        }
        return analyses

    def _offered(self, current: str | None) -> list[FieldChange]:
        nocodb = FakeNocoDB(**{self.POSITION: current})
        changes = _moderation(nocodb, self._analyses()).compare_with_court_decision(1, COLD_ID).changes
        return [change for change in changes if change.field.startswith(self.POSITION)]

    @pytest.mark.parametrize("current", [None, "Curated."])
    def test_each_part_is_offered(self, current: str | None) -> None:
        assert self._offered(current) == [
            FieldChange(self.POSITION, current, "Generated position."),
            FieldChange(self.OBITER, None, "Aside."),
            FieldChange(self.DISSENT, None, "Dissent."),
        ]

    def test_nothing_is_offered_again_once_the_record_has_it(self) -> None:
        assert self._offered("Generated position.\n\nObiter Dicta: Aside.\n\nDissenting Opinions: Dissent.") == []
        assert self._offered("Curated.\n\nObiter Dicta: Aside.") == [
            FieldChange(self.POSITION, "Curated.", "Generated position."),
            FieldChange(self.DISSENT, None, "Dissent."),
        ]

    @pytest.mark.parametrize("published", ["Old.", "Aside. And more.", "First.\n\nSecond."])
    def test_a_different_opinion_is_offered_as_a_replacement(self, published: str) -> None:
        assert FieldChange(self.OBITER, published, "Aside.") in self._offered(f"Curated.\n\nObiter Dicta: {published}")

    def test_a_record_with_only_an_opinion_has_no_position(self) -> None:
        assert self._offered("Obiter Dicta: Aside.\n\nDissenting Opinions: Dissent.") == [
            FieldChange(self.POSITION, None, "Generated position.")
        ]

    def test_replacing_the_position_keeps_opinions_the_analysis_lacks(self) -> None:
        current = "Curated.\n\nDissenting Opinions: Old."
        nocodb = FakeNocoDB(**{self.POSITION: current})
        service = _moderation(nocodb)
        version = service.compare_with_court_decision(1, COLD_ID).version

        service.update_court_decision(1, COLD_ID, [self.POSITION], version, MODERATOR)

        assert nocodb.updates == [(RECORD_ID, {self.POSITION: "Generated position.\n\nDissenting Opinions: Old."})]

    @pytest.mark.parametrize(
        ("current", "fields", "written"),
        [
            ("Curated.", [POSITION], "Generated position."),
            ("Curated.", [OBITER], "Curated.\n\nObiter Dicta: Aside."),
            ("Curated.", [DISSENT, OBITER], "Curated.\n\nObiter Dicta: Aside.\n\nDissenting Opinions: Dissent."),
            ("Curated.", [POSITION, DISSENT], "Generated position.\n\nDissenting Opinions: Dissent."),
            (None, [OBITER], "Obiter Dicta: Aside."),
            ("Curated.\n\nObiter Dicta: Old.", [POSITION], "Generated position.\n\nObiter Dicta: Old."),
            ("Curated.\n\nObiter Dicta: Old.", [OBITER], "Curated.\n\nObiter Dicta: Aside."),
            (
                "Curated.\n\nObiter Dicta: Old.\n\nDissenting Opinions: Old.",
                [POSITION, OBITER],
                "Generated position.\n\nObiter Dicta: Aside.\n\nDissenting Opinions: Old.",
            ),
            (
                "Curated.\n\nObiter Dicta: Old.",
                [DISSENT],
                "Curated.\n\nObiter Dicta: Old.\n\nDissenting Opinions: Dissent.",
            ),
        ],
    )
    def test_writes_the_chosen_parts_as_one_field(self, current: str | None, fields: list[str], written: str) -> None:
        nocodb, analyses = self._update(current, fields)

        assert nocodb.updates == [(RECORD_ID, {self.POSITION: written})]
        assert analyses.stored["updated_court_decision"]["previous_values"] == {self.POSITION: current}


class TestOpeningAnAnalysis:
    @pytest.mark.parametrize(
        ("category", "status", "wakes"),
        [
            ("case-analyzer", None, True),
            ("case-analyzer", "completed", True),
            ("case-analyzer", "approved", False),
            ("literature", None, False),
        ],
    )
    def test_starts_nocodb_when_it_may_be_moderated(self, category: str, status: str | None, wakes: bool) -> None:
        item = {"id": 1, "payload": {}, "moderation_status": status, "case_citation": "Citation"}
        suggestions = MagicMock()
        suggestions.get_suggestion_by_id.return_value = item
        analyses = MagicMock()
        analyses.get.return_value = item
        background = BackgroundTasks()
        user = {**EDITOR, "https://cold.global/roles": ["editor"]}

        detail = asyncio.run(get_suggestion_detail(category, 1, background, user, suggestions, analyses))

        assert detail.model_dump(by_alias=True)["caseCitation"] == "Citation"
        assert [task.func for task in background.tasks] == ([wake_nocodb] if wakes else [])

    @pytest.mark.parametrize(
        ("data", "name"),
        [
            ({"pdf_url": "https://blob.example/a1.pdf", "file_name": "Judgment.PDF"}, "Judgment.PDF"),
            ({"pdf_url": "https://blob.example/a1.pdf", "file_name": None}, "a1.pdf"),
            ({"file_name": "Judgment.pdf"}, None),
            (None, None),
        ],
    )
    def test_names_the_submitted_pdf(self, data: dict[str, Any] | None, name: str | None) -> None:
        item = {"id": 1, "payload": {}, "data": data, "moderation_status": "approved"}
        analyses = MagicMock()
        analyses.get.return_value = item
        user = {**EDITOR, "https://cold.global/roles": ["editor"]}

        detail = asyncio.run(get_suggestion_detail("case-analyzer", 1, BackgroundTasks(), user, MagicMock(), analyses))

        assert detail.submitted_pdf_name == name

    def _detail(self, category: str, payload: dict[str, Any]) -> dict[str, Any]:
        item = {"id": 1, "payload": payload, "moderation_status": "approved", "case_citation": "Citation"}
        source = MagicMock()
        source.get.return_value = source.get_suggestion_by_id.return_value = item
        user = {**EDITOR, "https://cold.global/roles": ["editor"]}
        detail = asyncio.run(get_suggestion_detail(category, 1, BackgroundTasks(), user, source, source))
        return detail.model_dump(by_alias=True)

    def test_shows_what_an_analysis_would_publish(self) -> None:
        detail = self._detail("case-analyzer", {"abstract": "Abstract.", "obiter_dicta": "Aside."})

        assert detail["proposedFields"] == [
            {"field": "Case Citation", "value": "Citation"},
            {"field": "Abstract", "value": "Abstract."},
        ]
        assert detail["searchText"] == "Citation"
        assert detail["unpublishableReason"] is None

    def test_opens_an_analysis_that_cannot_be_published(self) -> None:
        payload = {"abstract": {"unexpected": "shape"}, "courts_position": "Held."}

        detail = self._detail("case-analyzer", payload)

        assert detail["proposedFields"] is None
        assert detail["unpublishableReason"] == "Abstract holds structured data instead of text"
        assert detail["payload"] == payload

    def _listed(self, payload: dict[str, Any]) -> dict[str, Any]:
        analyses = MagicMock()
        analyses.list_analyses.return_value = [{"id": 1, "payload": payload, "case_citation": "Stored"}]
        (listed,) = asyncio.run(list_pending_suggestions("case-analyzer", False, EDITOR, MagicMock(), analyses))
        return listed.model_dump(by_alias=True)

    def test_lists_what_an_analysis_would_publish(self) -> None:
        payload = {
            "case_citation_edited": "Corrected",
            "jurisdiction": "Common law",
            "precise_jurisdiction": "India",
            "date": "2020-05-03",
        }

        listed = self._listed({"data": payload})

        assert (listed["caseCitation"], listed["jurisdiction"], listed["decisionDate"]) == ("Corrected", "India", "03.05.2020")

    def test_lists_an_analysis_that_cannot_be_published_by_its_stored_citation(self) -> None:
        listed = self._listed({"abstract": {"unexpected": "shape"}, "jurisdiction": "India"})

        assert (listed["caseCitation"], listed["jurisdiction"]) == ("Stored", None)

    def test_other_suggestions_have_no_proposal(self) -> None:
        assert self._detail("literature", {"abstract": "Abstract."})["proposedFields"] is None

    @pytest.mark.parametrize("error", [requests.ConnectionError("unavailable"), ValueError("not configured")])
    def test_an_unavailable_nocodb_is_ignored(self, error: Exception, monkeypatch: pytest.MonkeyPatch) -> None:
        def unavailable() -> NocoDBService:
            raise error

        monkeypatch.setattr(moderation, "nocodb_from_config", unavailable)

        wake_nocodb()


class TestSubmittedPdf:
    def _open(self, suggestion_id: int = 1, **data: Any) -> Any:
        analyses = FakeAnalyses()
        analyses.stored = data
        return open_submitted_pdf(suggestion_id, EDITOR, _moderation(FakeNocoDB(), analyses))

    def test_opens_in_the_browser_under_its_own_name(self) -> None:
        response = self._open(file_name='Décision "1"\r\n.pdf')

        assert response.body == b"%PDF"
        assert response.media_type == "application/pdf"
        assert response.headers["content-disposition"] == "inline; filename*=UTF-8''D%C3%A9cision%20%221%22%0D%0A.pdf"
        assert response.headers["cache-control"] == "private, no-store"

    @pytest.mark.parametrize(
        ("suggestion_id", "data", "status_code"),
        [(2, {}, 404), (1, {"pdf_url": None}, 404), (1, {"pdf_url": "https://blob.example/deleted.pdf"}, 500)],
    )
    def test_reports_a_pdf_that_cannot_be_opened(
        self, suggestion_id: int, data: dict[str, Any], status_code: int, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def missing(url: str) -> bytes:
            raise ValueError(f"Blob does not exist in storage: {url}")

        monkeypatch.setattr(moderation, "download_blob_with_managed_identity", missing)

        with pytest.raises(HTTPException) as exc:
            self._open(suggestion_id, **data)

        assert exc.value.status_code == status_code
        assert "blob.example" not in exc.value.detail


class TestSameDateDecisions:
    def _find(self, date: str | None, *, known: bool = True, suggestion_id: int = 1) -> tuple[dict[str, Any], list[Any]]:
        analyses = FakeAnalyses()
        analyses.decision_date = date
        row = {"cold_id": COLD_ID, "case_title": "Ice Cream", "case_citation": None, "date": "2018"}
        jurisdictions = [{"name": "Australia", "alpha_3_code": "AUS"}] if known else []
        with patch.object(Database, "execute_query", side_effect=[jurisdictions, [row]]) as query:
            found = find_same_date_decisions(suggestion_id, EDITOR, _moderation(FakeNocoDB(), analyses))
        return found.model_dump(by_alias=True), [call.args[1] for call in query.call_args_list]

    @pytest.mark.parametrize("date", ["2018-07-13", "13.07.2018"])
    def test_looks_up_the_jurisdiction_and_every_way_the_date_is_written(self, date: str) -> None:
        found, params = self._find(date)

        assert params == [
            {"jurisdiction": "Australia"},
            {
                "alpha_3_code": "AUS",
                "same_day": ["2018-07-13", "13.07.2018"],
                "only_year": ["2018", "2018-01-01", "01.01.2018"],
            },
        ]
        assert found == {
            "jurisdiction": "Australia",
            "date": "13.07.2018",
            "results": [{"coldId": COLD_ID, "caseCitation": None, "caseTitle": "Ice Cream", "date": "2018"}],
        }

    @pytest.mark.parametrize(
        ("date", "known", "looked_up"),
        [(None, True, ("Australia", None)), ("2018", True, ("Australia", None)), ("2018-07-13", False, (None, "13.07.2018"))],
    )
    def test_says_what_is_missing_instead_of_guessing(
        self, date: str | None, known: bool, looked_up: tuple[str | None, str | None]
    ) -> None:
        found, params = self._find(date, known=known)

        assert (found["jurisdiction"], found["date"]) == looked_up
        assert found["results"] == []
        assert len(params) == 1

    def test_unknown_suggestion(self) -> None:
        with pytest.raises(HTTPException) as exc:
            self._find("2018-07-13", suggestion_id=2)

        assert exc.value.status_code == 404


class FakeModeration:
    def __init__(self, error: Exception | None = None, failed_fields: list[str] | None = None) -> None:
        self.error = error
        self.failed_fields = failed_fields or []

    def compare_with_court_decision(self, suggestion_id: int, cold_id: str) -> CourtDecisionComparison:
        if self.error:
            raise self.error
        return CourtDecisionComparison(RECORD_ID, cold_id, "Citation", VERSION, [FieldChange("Abstract", None, "New")], None)

    def update_court_decision(self, suggestion_id: int, cold_id: str, *args: Any) -> CourtDecisionUpdate:
        if self.error:
            raise self.error
        return CourtDecisionUpdate(RECORD_ID, cold_id, ["Abstract"], {"Abstract": None}, self.failed_fields)


EDITOR = {"https://cold.global/email": MODERATOR}


def _call_compare(moderation: FakeModeration) -> Any:
    return compare_with_court_decision(1, COLD_ID, EDITOR, moderation)  # type: ignore[arg-type]


def _call_update(moderation: FakeModeration) -> Any:
    body = CourtDecisionUpdateRequest(fields=["Abstract"], version=VERSION)
    return update_court_decision(1, COLD_ID, body, EDITOR, moderation)  # type: ignore[arg-type]


class TestRoutes:
    @pytest.mark.parametrize(
        ("query", "citation", "matches"),
        [
            ("AgRg no AREsp Nº 250.873 - SP (2012/0229690-9)", "AgRg AREsp No 250873/SP", True),
            ("250873", "AgRg AREsp No 250873/SP", True),
            ("AREsp 250873", "REsp 1.250.873/SP", False),
            ("Cass. 1re civ., n° 08-16.943", "Cass civ 1, 0816943", True),
            ("[2018] FCA 1033", "[2018] FCA 1033", False),
        ],
    )
    def test_case_numbers_match_however_punctuated(self, query: str, citation: str, matches: bool) -> None:
        pattern = case_number_pattern(query)

        found = pattern is not None and re.search(pattern, re.sub(NUMBER_SEPARATORS, "", citation)) is not None

        assert found is matches

    def test_live_search_pages_by_title_and_citation(self) -> None:
        row = {"cold_id": COLD_ID, "case_title": "Ice Cream", "case_citation": None, "date": "2018", "total": 6}
        with patch.object(Database, "execute_query", return_value=[row]) as query:
            matches = find_decisions_for_moderation(" Ice Cream ", 2, 5, EDITOR)
        sql, params = query.call_args.args
        assert "data_views.rel_court_decisions" in sql
        assert "case_title, case_citation" in sql
        assert params == {
            "query": "Ice Cream",
            "separators": NUMBER_SEPARATORS,
            "case_numbers": None,
            "offset": 5,
            "limit": 5,
        }
        assert matches.total_matches == 6
        assert matches.results[0].cold_id == COLD_ID

    @pytest.mark.parametrize("call", [_call_compare, _call_update])
    @pytest.mark.parametrize(
        ("error", "status_code"),
        [
            (SuggestionNotFoundError("missing"), 404),
            (CourtDecisionNotFoundError(COLD_ID), 404),
            (SuggestionAlreadyModeratedError("approved"), 409),
            (StaleReconciliationError(), 409),
            (CourtDecisionChangedError(COLD_ID), 409),
            (CourtDecisionAmbiguousError(COLD_ID), 409),
            (CourtDecisionNotWrittenError(COLD_ID, ["Jurisdictions"]), 502),
            (UNCONFIRMED, 502),
            (StructuredDataError("theme"), 422),
            (RuntimeError("boom"), 500),
        ],
    )
    def test_errors_map_to_status_codes(
        self, call: Callable[[FakeModeration], Any], error: Exception, status_code: int
    ) -> None:
        with pytest.raises(HTTPException) as exc:
            call(FakeModeration(error))
        assert exc.value.status_code == status_code

    def test_comparison_is_serialized_in_camel_case(self) -> None:
        assert _call_compare(FakeModeration()).model_dump(by_alias=True) == {
            "coldId": COLD_ID,
            "caseCitation": "Citation",
            "version": VERSION,
            "changes": [{"field": "Abstract", "current": None, "proposed": "New"}],
        }

    def test_partial_update_names_what_is_missing(self) -> None:
        result = _call_update(FakeModeration(failed_fields=["Official Source (PDF)"]))

        assert result.status == "partial"
        assert "Official Source (PDF)" in result.message

    @pytest.mark.parametrize(
        "endpoint",
        [
            compare_with_court_decision,
            update_court_decision,
            find_decisions_for_moderation,
            find_same_date_decisions,
            reconcile_court_decision,
            open_submitted_pdf,
        ],
    )
    def test_requires_a_moderator(self, endpoint: Callable[..., Any]) -> None:
        route = next(r for r in router.routes if isinstance(r, APIRoute) and r.endpoint is endpoint)

        assert require_editor_or_admin in [dependency.call for dependency in route.dependant.dependencies]
