"""Tests for moderation decisions: one decision per suggestion, nothing recorded on failure."""

import asyncio
from collections.abc import Callable, Generator, Iterator
from contextlib import contextmanager
from inspect import iscoroutinefunction
from typing import Any, override
from unittest.mock import MagicMock

import pytest
import requests
import sqlalchemy as sa
from fastapi import BackgroundTasks, HTTPException
from fastapi.routing import APIRoute
from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth import require_editor_or_admin
from app.routes.case_analyzer import submit_for_approval
from app.routes.suggestions import (
    _TYPED_SUGGESTION_ROUTES,
    approve_suggestion,
    create_court_decision,
    delete_suggestion,
    get_suggestion_detail,
    preview_court_decision,
    reconcile_creation,
    reject_suggestion,
    router,
)
from app.schemas.suggestions import CourtDecisionCreateRequest, ReconcileCreationRequest
from app.services import suggestion_approval
from app.services.case_analysis_store import AnalysisUnfinishedError, CaseAnalysisStore, PendingDecisionWriteError
from app.services.moderation import (
    CASE_ANALYZER,
    CASE_ANALYZER_APPROVAL_NOTE,
    JURISDICTION_PAYLOAD_KEYS,
    RESERVED_PAYLOAD_FIELDS,
    THEME_PAYLOAD_KEYS,
    CreatedRecordExistsError,
    CreationRefusedError,
    CreationVerificationError,
    ModerationService,
    StaleReconciliationError,
    SuggestedEditError,
    UnknownCategoryError,
    category_for_slug,
)
from app.services.moderation_writer import MainDBWriter, SavedRecord
from app.services.nocodb import WriteOutcomeUnknownError
from app.services.proposed_court_decision import AnalysisChangedError, FieldSelection
from app.services.suggestions import (
    SuggestionAlreadyModeratedError,
    SuggestionNotFoundError,
    SuggestionService,
    suggestions_db_manager,
)

MODERATOR = "editor@cold.global"
LITERATURE = category_for_slug("literature")


def _http_error(status: int, body: str = "") -> requests.HTTPError:
    response = requests.Response()
    response.status_code = status
    response._content = body.encode()
    return requests.HTTPError(response=response)


class FakeNocoDB:
    def __init__(self, fail_create: bool = False) -> None:
        self.fail_create = fail_create
        self.created: list[dict[str, Any]] = []
        self.links: list[dict[str, Any]] = []

    def list_jurisdictions(self, name: str) -> list[int]:
        return [5]

    def create_row(self, table_id: str, data: dict[str, Any]) -> dict[str, Any]:
        if self.fail_create:
            raise _http_error(422)
        self.created.append(data)
        return {"Id": 77}

    def wake(self) -> None:
        pass

    def get_row(self, table_id: str, record_id: str, fields: list[str]) -> dict[str, Any]:
        if record_id != "77" or not self.created:
            raise _http_error(404, '{"error":"ERR_RECORD_NOT_FOUND"}')
        row = {"Id": 77, **self.created[-1]}
        return {title: row.get(title) for title in fields}

    def link_records(self, **kwargs: Any) -> None:
        self.links.append(kwargs)

    def upload_file(self, **kwargs: Any) -> None:
        raise AssertionError("no PDF is attached in these tests")


def _insert_analysis(engine: sa.Engine, table: sa.Table, **values: Any) -> None:
    row = {
        "id": 1,
        "data": {"file_name": "decision.pdf"},
        "submitted_data": {
            "abstract": "Abstract text.",
            "courts_position": "The court applied Swiss law.",
            "jurisdiction": "Switzerland",
            "raw_data": "{}",
        },
        "moderation_status": "pending",
        **values,
    }
    with engine.begin() as connection:
        connection.execute(table.insert().values(**row))


def _row(engine: sa.Engine, table: sa.Table) -> dict[str, Any]:
    with engine.connect() as connection:
        return dict(connection.execute(sa.select(table)).mappings().one())


def _moderation(analyses: CaseAnalysisStore, nocodb: FakeNocoDB) -> ModerationService:
    return ModerationService(
        SuggestionService(),
        analyses,
        writer_factory=lambda: MainDBWriter(sa.create_engine("sqlite://")),
        nocodb_factory=lambda: nocodb,  # type: ignore[arg-type, return-value]
    )


class TestCaseAnalyzerDecisions:
    def test_interrupted_update_preserves_status_and_blocks_decisions(
        self, case_analyzer_table: tuple[sa.Engine, sa.Table]
    ) -> None:
        engine, table = case_analyzer_table
        _insert_analysis(engine, table, moderation_status="completed")
        analyses = CaseAnalysisStore(table)
        with analyses.lock_for_decision(1) as analysis:
            analysis.save_data({"pending_court_decision": {"operation_id": "test"}})
        assert _row(engine, table)["moderation_status"] == "completed"
        service = _moderation(analyses, FakeNocoDB())
        with pytest.raises(PendingDecisionWriteError):
            service.approve(CASE_ANALYZER, 1, MODERATOR)
        with pytest.raises(PendingDecisionWriteError):
            service.reject(CASE_ANALYZER, 1, MODERATOR)
        with pytest.raises(PendingDecisionWriteError):
            analyses.delete(1)
        with pytest.raises(PendingDecisionWriteError):
            analyses.submit(1, {"abstract": "late edit"})
        assert _row(engine, table)["data"]["pending_court_decision"]["operation_id"] == "test"

    @pytest.mark.parametrize("endpoint", [submit_for_approval, delete_suggestion])
    def test_waiting_for_an_update_does_not_block_other_requests(self, endpoint: Callable[..., Any]) -> None:
        assert not iscoroutinefunction(endpoint)

    def test_approve_creates_record_and_marks_approved(self, case_analyzer_table: tuple[sa.Engine, sa.Table]) -> None:
        engine, table = case_analyzer_table
        _insert_analysis(engine, table)
        nocodb = FakeNocoDB()

        saved = _moderation(CaseAnalysisStore(table), nocodb).approve(CASE_ANALYZER, 1, MODERATOR)

        assert saved == SavedRecord(77, [])
        assert nocodb.created[0]["Abstract"] == "Abstract text."
        assert nocodb.links[0]["linked_record_ids"] == [5]
        row = _row(engine, table)
        assert row["moderation_status"] == "approved"
        assert row["data"]["moderated_by"] == MODERATOR
        assert row["data"]["merged_record_id"] == 77
        assert row["data"]["moderation_note"] == CASE_ANALYZER_APPROVAL_NOTE

    def test_an_unconfirmed_link_is_reported_without_undoing_the_approval(
        self, case_analyzer_table: tuple[sa.Engine, sa.Table]
    ) -> None:
        class UnconfirmedLink(FakeNocoDB):
            @override
            def link_records(self, **kwargs: Any) -> None:
                raise WriteOutcomeUnknownError("no answer")

        engine, table = case_analyzer_table
        _insert_analysis(engine, table)

        saved = _moderation(CaseAnalysisStore(table), UnconfirmedLink()).approve(CASE_ANALYZER, 1, MODERATOR)

        assert saved == SavedRecord(77, ["Jurisdictions"])
        row = _row(engine, table)
        assert row["moderation_status"] == "approved"
        assert row["data"]["moderation_note"] == f"{CASE_ANALYZER_APPROVAL_NOTE}; could not confirm: Jurisdictions"

    def test_legacy_payload_is_published(self, case_analyzer_table: tuple[sa.Engine, sa.Table]) -> None:
        engine, table = case_analyzer_table
        legacy = {"abstract": "Draft.", "abstract_edited": "Edited.", "precise_jurisdiction": "Switzerland"}
        _insert_analysis(engine, table, submitted_data=None, data=legacy)
        nocodb = FakeNocoDB()

        _moderation(CaseAnalysisStore(table), nocodb).approve(CASE_ANALYZER, 1, MODERATOR)

        assert nocodb.created == [{"Abstract": "Edited."}]
        assert len(nocodb.links) == 1
        row = _row(engine, table)
        assert row["moderation_status"] == "approved"
        assert legacy.items() <= row["data"].items()

    def test_failed_approval_leaves_suggestion_pending(self, case_analyzer_table: tuple[sa.Engine, sa.Table]) -> None:
        engine, table = case_analyzer_table
        _insert_analysis(engine, table, submitted_data=None, data={"abstract": "Legacy abstract."})

        nocodb = FakeNocoDB(fail_create=True)
        service = _moderation(CaseAnalysisStore(table), nocodb)
        with pytest.raises(CreationRefusedError):
            service.approve(CASE_ANALYZER, 1, MODERATOR)

        assert _row(engine, table)["moderation_status"] == "pending"
        assert "pending_court_decision" not in _row(engine, table)["data"]
        nocodb.fail_create = False
        assert service.approve(CASE_ANALYZER, 1, MODERATOR).record_id == 77

    def test_second_decision_is_refused(self, case_analyzer_table: tuple[sa.Engine, sa.Table]) -> None:
        engine, table = case_analyzer_table
        _insert_analysis(engine, table)
        moderation = _moderation(CaseAnalysisStore(table), FakeNocoDB())
        moderation.reject(CASE_ANALYZER, 1, MODERATOR)

        with pytest.raises(SuggestionAlreadyModeratedError) as approve_error:
            moderation.approve(CASE_ANALYZER, 1, MODERATOR)
        with pytest.raises(SuggestionAlreadyModeratedError):
            moderation.reject(CASE_ANALYZER, 1, MODERATOR)

        assert approve_error.value.status == "rejected"
        assert _row(engine, table)["moderation_status"] == "rejected"

    @pytest.mark.parametrize("status", ["draft", "analyzing", "failed"])
    def test_an_unfinished_analysis_cannot_be_decided(
        self, case_analyzer_table: tuple[sa.Engine, sa.Table], status: str
    ) -> None:
        engine, table = case_analyzer_table
        _insert_analysis(engine, table, moderation_status=status)
        before = _row(engine, table)
        nocodb = FakeNocoDB()
        moderation = _moderation(CaseAnalysisStore(table), nocodb)

        with pytest.raises(AnalysisUnfinishedError, match=status):
            moderation.approve(CASE_ANALYZER, 1, MODERATOR)
        with pytest.raises(AnalysisUnfinishedError, match=status):
            moderation.create_court_decision(1, FieldSelection(["abstract"], "version"), MODERATOR)
        with pytest.raises(AnalysisUnfinishedError, match=status):
            moderation.reject(CASE_ANALYZER, 1, MODERATOR)

        assert nocodb.created == []
        assert _row(engine, table) == before

    @pytest.mark.parametrize("status", ["pending", "completed", None])
    def test_a_finished_analysis_can_be_decided(
        self, case_analyzer_table: tuple[sa.Engine, sa.Table], status: str | None
    ) -> None:
        engine, table = case_analyzer_table
        _insert_analysis(engine, table, moderation_status=status)

        _moderation(CaseAnalysisStore(table), FakeNocoDB()).approve(CASE_ANALYZER, 1, MODERATOR)

        assert _row(engine, table)["moderation_status"] == "approved"

    @pytest.mark.parametrize("status", ["analyzing", "failed"])
    def test_an_interrupted_update_can_be_finished_after_a_new_run_started(
        self, case_analyzer_table: tuple[sa.Engine, sa.Table], status: str
    ) -> None:
        engine, table = case_analyzer_table
        pending = {"operation_id": "test", "record_id": 77, "cold_id": "CD-CHE-1", "changes": []}
        _insert_analysis(engine, table, moderation_status=status, data={"pending_court_decision": pending})

        service = _moderation(CaseAnalysisStore(table), FakeNocoDB())
        with pytest.raises(StaleReconciliationError):
            service.reconcile_creation(1, "test", None, MODERATOR)
        service.reconcile_court_decision(1, "test", [], MODERATOR)

        assert "pending_court_decision" not in _row(engine, table)["data"]

    def test_missing_suggestion_is_not_found(self, case_analyzer_table: tuple[sa.Engine, sa.Table]) -> None:
        _, table = case_analyzer_table

        with pytest.raises(SuggestionNotFoundError):
            _moderation(CaseAnalysisStore(table), FakeNocoDB()).reject(CASE_ANALYZER, 404, MODERATOR)


class TestCreationRecovery:
    def test_does_not_insert_if_the_review_cannot_be_recorded(
        self, case_analyzer_table: tuple[sa.Engine, sa.Table], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        engine, table = case_analyzer_table
        _insert_analysis(engine, table)
        nocodb = FakeNocoDB()
        service = _moderation(CaseAnalysisStore(table), nocodb)
        monkeypatch.setattr(Session, "commit", MagicMock(side_effect=RuntimeError("commit failed")))
        with pytest.raises(RuntimeError, match="commit failed"):
            service.approve(CASE_ANALYZER, 1, MODERATOR)
        assert not nocodb.created
        assert "pending_court_decision" not in _row(engine, table)["data"]

    @pytest.mark.parametrize("body", [{}, {"recordId": 0}, {"recordId": True}, {"recordId": -1}])
    def test_requires_a_positive_id_or_explicit_null(self, body: dict[str, Any]) -> None:
        with pytest.raises(ValidationError):
            ReconcileCreationRequest.model_validate({"operationId": "op", **body})

    @pytest.mark.parametrize("known_id", [77, None])
    def test_interrupted_commit_never_replays_the_insert(
        self, case_analyzer_table: tuple[sa.Engine, sa.Table], monkeypatch: pytest.MonkeyPatch, known_id: int | None
    ) -> None:
        engine, table = case_analyzer_table
        _insert_analysis(engine, table)
        nocodb = FakeNocoDB()
        service = _moderation(CaseAnalysisStore(table), nocodb)
        commit = Session.commit

        def interrupt(session: Session) -> None:
            if nocodb.links or (known_id is None and nocodb.created):
                raise RuntimeError("commit failed")
            commit(session)

        with monkeypatch.context() as patch:
            patch.setattr(Session, "commit", interrupt)
            with pytest.raises(RuntimeError, match="commit failed"):
                service.approve(CASE_ANALYZER, 1, MODERATOR)

        pending = _row(engine, table)["data"]["pending_court_decision"]
        assert pending["record_id"] == known_id
        assert pending["fields"]["Jurisdictions"] == "Switzerland"
        with pytest.raises(PendingDecisionWriteError):
            service.approve(CASE_ANALYZER, 1, MODERATOR)
        if known_id is not None:
            with pytest.raises(StaleReconciliationError):
                service.reconcile_creation(1, pending["operation_id"], 123, MODERATOR)
            with pytest.raises(CreatedRecordExistsError):
                service.reconcile_creation(1, pending["operation_id"], None, MODERATOR)
        service.reconcile_creation(1, pending["operation_id"], 77, MODERATOR)
        assert len(nocodb.created) == 1
        assert len(nocodb.links) == (1 if known_id else 0)
        row = _row(engine, table)
        assert row["moderation_status"] == "approved"
        assert row["data"]["merged_record_id"] == 77
        assert "pending_court_decision" not in row["data"]
        assert row["data"]["reconciled_court_decisions"][0]["verified_record_id"] == 77

    @pytest.mark.parametrize("receipt", [None, {}, {"Id": "unreadable"}, {"Id": 0}])
    def test_unknown_creation_blocks_decisions_until_explicitly_verified(
        self, case_analyzer_table: tuple[sa.Engine, sa.Table], receipt: dict[str, Any] | None
    ) -> None:
        class LostReceipt(FakeNocoDB):
            @override
            def create_row(self, table_id: str, data: dict[str, Any]) -> dict[str, Any]:
                self.created.append(data)
                if receipt is None:
                    raise WriteOutcomeUnknownError("Timed out")
                return receipt

        engine, table = case_analyzer_table
        _insert_analysis(engine, table)
        store = CaseAnalysisStore(table)
        nocodb = LostReceipt()
        service = _moderation(store, nocodb)
        selection = FieldSelection(["Abstract"], service.preview_court_decision(1).version)
        with pytest.raises(WriteOutcomeUnknownError):
            service.create_court_decision(1, selection, MODERATOR)
        user = {**EDITOR, "https://cold.global/roles": ["editor"]}
        detail = asyncio.run(get_suggestion_detail("case-analyzer", 1, BackgroundTasks(), user, MagicMock(), store))
        pending = detail.model_dump(by_alias=True)["pendingCourtDecision"]
        assert pending["kind"] == "create"
        assert pending["recordId"] is None
        assert pending["fields"] == {"Abstract": "Abstract text."}
        operation = pending["operationId"]
        with pytest.raises(PendingDecisionWriteError):
            service.create_court_decision(1, selection, MODERATOR)
        with pytest.raises(PendingDecisionWriteError):
            service.approve(CASE_ANALYZER, 1, MODERATOR)
        with pytest.raises(PendingDecisionWriteError):
            service.reject(CASE_ANALYZER, 1, MODERATOR)
        with pytest.raises(PendingDecisionWriteError):
            store.delete(1)
        with pytest.raises(StaleReconciliationError):
            service.reconcile_court_decision(1, operation, [], MODERATOR)
        with pytest.raises(StaleReconciliationError):
            service.reconcile_creation(1, "stale", None, MODERATOR)
        with pytest.raises(CreationVerificationError):
            service.reconcile_creation(1, operation, 999, MODERATOR)
        assert len(nocodb.created) == 1
        body = ReconcileCreationRequest(operation_id=operation, record_id=None)
        assert reconcile_creation(1, body, user, service).status == "pending"
        assert "pending_court_decision" not in _row(engine, table)["data"]
        with pytest.raises(StaleReconciliationError):
            service.reconcile_creation(1, operation, 77, MODERATOR)
        service.reject(CASE_ANALYZER, 1, MODERATOR)
        assert _row(engine, table)["moderation_status"] == "rejected"

    def test_sends_nothing_while_nocodb_is_unavailable(self, case_analyzer_table: tuple[sa.Engine, sa.Table]) -> None:
        class StoppedNocoDB(FakeNocoDB):
            @override
            def wake(self) -> None:
                raise requests.ConnectionError("refused")

        engine, table = case_analyzer_table
        _insert_analysis(engine, table)
        nocodb = StoppedNocoDB()
        with pytest.raises(HTTPException, match="no court decision was created") as exc:
            approve_suggestion("case-analyzer", 1, EDITOR, _moderation(CaseAnalysisStore(table), nocodb))
        assert exc.value.status_code == 502
        assert not nocodb.created
        assert "pending_court_decision" not in _row(engine, table)["data"]

    @pytest.mark.parametrize(
        ("fields", "stored", "accepted"),
        [
            ({"Abstract": "Reviewed text."}, {"Abstract": "Another decision."}, False),
            ({"Abstract": "Reviewed\ntext."}, {"Abstract": "Reviewed text. "}, True),
            ({"Abstract": "Reviewed.", "Quote": "Art. 1"}, {"Abstract": "Corrected.", "Quote": "Art. 1"}, True),
            ({"Abstract": "Reviewed.", "Date": "2020"}, {"Abstract": "Another decision.", "Date": "2020"}, False),
            ({"Date": "2020"}, {"Date": "2020"}, True),
            ({"Date": "2020"}, {"Date": None}, False),
            (
                {"Court's Position (Obiter Dicta)": "An aside."},
                {"Court's Position": "Obiter Dicta: An aside."},
                True,
            ),
            ({"Jurisdictions": "Switzerland"}, {}, True),
        ],
    )
    def test_an_entered_record_must_hold_the_reviewed_text(
        self,
        case_analyzer_table: tuple[sa.Engine, sa.Table],
        fields: dict[str, str],
        stored: dict[str, Any],
        accepted: bool,
    ) -> None:
        engine, table = case_analyzer_table
        pending = {"kind": "create", "operation_id": "op", "fields": fields, "record_id": None}
        _insert_analysis(engine, table, data={"pending_court_decision": pending})
        nocodb = FakeNocoDB()
        nocodb.created.append(stored)
        service = _moderation(CaseAnalysisStore(table), nocodb)
        if accepted:
            service.reconcile_creation(1, "op", 77, MODERATOR)
        else:
            with pytest.raises(CreationVerificationError):
                service.reconcile_creation(1, "op", 77, MODERATOR)
        assert _row(engine, table)["moderation_status"] == ("approved" if accepted else "pending")

    @pytest.mark.parametrize(
        ("answer", "returned"),
        [
            (_http_error(404, '{"error":"ERR_RECORD_NOT_FOUND"}'), True),
            (_http_error(404, "Container App stopped"), False),
            (_http_error(503), False),
            (requests.ConnectionError("refused"), False),
        ],
    )
    def test_a_saved_record_must_be_gone_before_the_analysis_returns(
        self, case_analyzer_table: tuple[sa.Engine, sa.Table], answer: Exception, returned: bool
    ) -> None:
        engine, table = case_analyzer_table
        pending = {"kind": "create", "operation_id": "op", "fields": {"Abstract": "Text."}, "record_id": 77}
        _insert_analysis(engine, table, data={"pending_court_decision": pending})
        nocodb = MagicMock()
        nocodb.get_row.side_effect = answer
        service = _moderation(CaseAnalysisStore(table), nocodb)
        if returned:
            service.reconcile_creation(1, "op", None, MODERATOR)
        else:
            with pytest.raises(CreationVerificationError):
                service.reconcile_creation(1, "op", None, MODERATOR)
        row = _row(engine, table)
        assert row["moderation_status"] == "pending"
        assert ("pending_court_decision" in row["data"]) is not returned


class TestCreateFromChosenFields:
    """A moderator publishes part of an analysis as a new court decision."""

    PDF_URL = "https://blob.example/decision.pdf"

    class UploadingNocoDB(FakeNocoDB):
        def __init__(self) -> None:
            super().__init__()
            self.uploads: list[str] = []

        @override
        def upload_file(self, **kwargs: Any) -> None:
            self.uploads.append(kwargs["filename"])

    @pytest.fixture(autouse=True)
    def pdf_content(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def download(url: str) -> bytes:
            assert url == self.PDF_URL
            return b"%PDF"

        monkeypatch.setattr(suggestion_approval, "download_blob_with_managed_identity", download)

    def _insert(self, case_analyzer_table: tuple[sa.Engine, sa.Table]) -> None:
        _insert_analysis(*case_analyzer_table, data={"file_name": "decision.pdf", "pdf_url": self.PDF_URL})

    def test_preview_lists_everything_that_can_be_published(self, case_analyzer_table: tuple[sa.Engine, sa.Table]) -> None:
        self._insert(case_analyzer_table)
        nocodb = self.UploadingNocoDB()

        preview = _moderation(CaseAnalysisStore(case_analyzer_table[1]), nocodb).preview_court_decision(1)

        assert preview.fields == {
            "Abstract": "Abstract text.",
            "Court's Position": "The court applied Swiss law.",
            "Jurisdictions": "Switzerland",
            "Official Source (PDF)": "decision.pdf",
        }
        assert nocodb.created == []
        assert _row(*case_analyzer_table)["moderation_status"] == "pending"

    @pytest.mark.parametrize(
        ("fields", "created", "links", "uploads"),
        [
            (["Abstract"], {"Abstract": "Abstract text."}, 0, []),
            (["Abstract", "Jurisdictions"], {"Abstract": "Abstract text."}, 1, []),
            (["Abstract", "Official Source (PDF)"], {"Abstract": "Abstract text."}, 0, ["decision.pdf"]),
        ],
    )
    def test_publishes_only_the_chosen_fields(
        self,
        case_analyzer_table: tuple[sa.Engine, sa.Table],
        fields: list[str],
        created: dict[str, Any],
        links: int,
        uploads: list[str],
    ) -> None:
        self._insert(case_analyzer_table)
        nocodb = self.UploadingNocoDB()
        moderation = _moderation(CaseAnalysisStore(case_analyzer_table[1]), nocodb)
        selection = FieldSelection(fields, moderation.preview_court_decision(1).version)

        assert moderation.create_court_decision(1, selection, MODERATOR) == SavedRecord(77, [])

        assert nocodb.created == [created]
        assert len(nocodb.links) == links
        assert nocodb.uploads == uploads
        row = _row(*case_analyzer_table)
        assert row["moderation_status"] == "approved"
        assert row["data"]["merged_record_id"] == 77
        assert row["data"]["moderation_note"] == f"Created a court decision with: {', '.join(fields)}"

    @pytest.mark.parametrize("failure", ["unknown jurisdiction", "refused", "unconfirmed"])
    def test_warns_about_additions_that_may_be_missing(
        self, case_analyzer_table: tuple[sa.Engine, sa.Table], failure: str
    ) -> None:
        class FailingAdditions(FakeNocoDB):
            @override
            def list_jurisdictions(self, name: str) -> list[int]:
                return [] if failure == "unknown jurisdiction" else [5]

            @override
            def link_records(self, **kwargs: Any) -> None:
                self._fail()

            @override
            def upload_file(self, **kwargs: Any) -> None:
                self._fail()

            def _fail(self) -> None:
                raise WriteOutcomeUnknownError("no answer") if failure == "unconfirmed" else RuntimeError("refused")

        self._insert(case_analyzer_table)
        nocodb = FailingAdditions()
        moderation = _moderation(CaseAnalysisStore(case_analyzer_table[1]), nocodb)
        body = CourtDecisionCreateRequest(
            fields=["Abstract", "Jurisdictions", "Official Source (PDF)"],
            version=moderation.preview_court_decision(1).version,
        )

        result = create_court_decision(1, body, EDITOR, moderation)

        assert result.status == "partial"
        assert "may be missing: Jurisdictions, Official Source (PDF). Check record 77 in NocoDB" in result.message
        assert len(nocodb.created) == 1
        row = _row(*case_analyzer_table)
        assert row["moderation_status"] == "approved"
        assert row["data"]["moderation_note"].endswith("; could not confirm: Jurisdictions, Official Source (PDF)")

    @pytest.mark.parametrize("fields", [[], ["Quote"], ["Abstract", "Quote"]])
    def test_refuses_fields_the_analysis_does_not_have(
        self, case_analyzer_table: tuple[sa.Engine, sa.Table], fields: list[str]
    ) -> None:
        self._insert(case_analyzer_table)
        nocodb = self.UploadingNocoDB()
        moderation = _moderation(CaseAnalysisStore(case_analyzer_table[1]), nocodb)
        version = moderation.preview_court_decision(1).version

        with pytest.raises(AnalysisChangedError):
            moderation.create_court_decision(1, FieldSelection(fields, version), MODERATOR)

        assert nocodb.created == []
        assert _row(*case_analyzer_table)["moderation_status"] == "pending"

    @pytest.mark.parametrize(
        ("fields", "position"),
        [
            (["Court's Position"], "Held."),
            (["Court's Position", "Court's Position (Dissenting Opinions)"], "Held.\n\nDissenting Opinions: Dissent."),
            (["Court's Position (Obiter Dicta)"], "Obiter Dicta: Aside."),
            (None, "Held.\n\nObiter Dicta: Aside.\n\nDissenting Opinions: Dissent."),
        ],
    )
    def test_opinions_are_chosen_apart_from_the_position(
        self, case_analyzer_table: tuple[sa.Engine, sa.Table], fields: list[str] | None, position: str
    ) -> None:
        _insert_analysis(
            *case_analyzer_table,
            submitted_data={
                "courts_position": "Held.",
                "obiter_dicta": "Aside.",
                "dissenting_opinions": "Dissent.",
                "jurisdiction": "India",
            },
        )
        nocodb = FakeNocoDB()
        moderation = _moderation(CaseAnalysisStore(case_analyzer_table[1]), nocodb)

        if fields is None:
            moderation.approve(CASE_ANALYZER, 1, MODERATOR)
        else:
            version = moderation.preview_court_decision(1).version
            moderation.create_court_decision(1, FieldSelection(fields, version), MODERATOR)

        assert nocodb.created == [{"Court's Position": position}]

    def test_an_edit_after_the_preview_is_not_published(self, case_analyzer_table: tuple[sa.Engine, sa.Table]) -> None:
        self._insert(case_analyzer_table)
        nocodb = self.UploadingNocoDB()
        engine, table = case_analyzer_table
        moderation = _moderation(CaseAnalysisStore(table), nocodb)
        version = moderation.preview_court_decision(1).version
        with engine.begin() as connection:
            connection.execute(table.update().values(submitted_data={"abstract": "Edited after the preview."}))

        with pytest.raises(AnalysisChangedError):
            moderation.create_court_decision(1, FieldSelection(["Abstract"], version), MODERATOR)

        assert nocodb.created == []

    def test_missing_suggestion_has_no_preview(self, case_analyzer_table: tuple[sa.Engine, sa.Table]) -> None:
        with pytest.raises(SuggestionNotFoundError):
            _moderation(CaseAnalysisStore(case_analyzer_table[1]), FakeNocoDB()).preview_court_decision(404)

    def test_routes_preview_then_create(self, case_analyzer_table: tuple[sa.Engine, sa.Table]) -> None:
        self._insert(case_analyzer_table)
        moderation = _moderation(CaseAnalysisStore(case_analyzer_table[1]), self.UploadingNocoDB())

        preview = preview_court_decision(1, EDITOR, moderation)
        assert preview.model_dump(by_alias=True)["fields"][0] == {"field": "Abstract", "value": "Abstract text."}
        with pytest.raises(HTTPException) as changed:
            create_court_decision(1, CourtDecisionCreateRequest(fields=["Abstract"], version="old"), EDITOR, moderation)
        assert changed.value.status_code == 409
        body = CourtDecisionCreateRequest(fields=["Abstract"], version=preview.version)
        assert create_court_decision(1, body, EDITOR, moderation).status == "success"

    @pytest.mark.parametrize("endpoint", [preview_court_decision, create_court_decision, reconcile_creation])
    def test_requires_a_moderator(self, endpoint: Callable[..., Any]) -> None:
        route = next(r for r in router.routes if isinstance(r, APIRoute) and r.endpoint is endpoint)

        assert require_editor_or_admin in [dependency.call for dependency in route.dependant.dependencies]


class TestLockForModeration:
    @pytest.fixture
    def literature_table(self, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[sa.Engine, sa.Table]]:
        metadata = sa.MetaData()
        table = sa.Table(
            "suggestions_literature",
            metadata,
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("created_at", sa.DateTime),
            sa.Column("source", sa.Text),
            sa.Column("token_sub", sa.Text),
            sa.Column("payload", sa.JSON, nullable=False),
            sa.Column("moderation_status", sa.String(32)),
        )
        for name in ("suggestions_case_analyzer", "entity_feedback"):
            sa.Table(name, metadata, sa.Column("moderation_status", sa.String(32)))
        engine = sa.create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        metadata.create_all(engine)
        with engine.begin() as connection:
            connection.execute(
                table.insert(),
                [
                    {"id": 1, "payload": {"title": "Pending"}, "moderation_status": None},
                    {"id": 2, "payload": {"title": "Decided", "moderation_status": "rejected"}, "moderation_status": None},
                    {"id": 3, "payload": {"title": "Approved"}, "moderation_status": "approved"},
                    {"id": 4, "payload": {"moderation_status": None}, "moderation_status": None},
                ],
            )

        @contextmanager
        def get_session() -> Generator[Session]:
            with Session(engine) as session:
                yield session

        monkeypatch.setattr(suggestions_db_manager, "get_session", get_session)
        yield engine, table
        engine.dispose()

    def _service(self, table: sa.Table) -> SuggestionService:
        service = SuggestionService.__new__(SuggestionService)
        service.tables = {"literature": table}
        return service

    def test_pending_count_matches_list_for_missing_and_null_status(self, literature_table: tuple[sa.Engine, sa.Table]) -> None:
        service = self._service(literature_table[1])
        pending = service.list_pending("literature")

        assert {row["id"] for row in pending} == {1, 4}
        assert service.count_pending_by_category()["literature"] == len(pending)

    def test_undecided_row_is_yielded(self, literature_table: tuple[sa.Engine, sa.Table]) -> None:
        _, table = literature_table
        with self._service(table).lock_for_moderation("literature", 1) as session:
            assert isinstance(session, Session)

    @pytest.mark.parametrize(("suggestion_id", "status"), [(2, "rejected"), (3, "approved")])
    def test_decision_in_payload_or_column_is_refused(
        self, literature_table: tuple[sa.Engine, sa.Table], suggestion_id: int, status: str
    ) -> None:
        _, table = literature_table
        with pytest.raises(SuggestionAlreadyModeratedError) as exc:
            with self._service(table).lock_for_moderation("literature", suggestion_id):
                pytest.fail("a decided suggestion must not be locked for a new decision")
        assert exc.value.status == status


class FakeSuggestions:
    """Records the calls a default-category decision makes on the suggestion store."""

    def __init__(self, payload: dict[str, Any], decided: str | None = None) -> None:
        self.payload = payload
        self.decided = decided
        self.calls: list[tuple[str, Any]] = []
        self.note: str | None = None

    @contextmanager
    def lock_for_moderation(self, table: str, suggestion_id: int) -> Generator[str]:
        if self.decided is not None:
            raise SuggestionAlreadyModeratedError(self.decided)
        self.calls.append(("lock", table))
        yield "locked-session"
        self.calls.append(("commit", table))

    def get_suggestion_by_id(self, table: str, suggestion_id: int, *, session: Any = None) -> dict[str, Any]:
        return {"id": suggestion_id, "payload": dict(self.payload)}

    def mark_status(self, table: str, suggestion_id: int, status: str, moderator: str, **kwargs: Any) -> None:
        self.calls.append(("mark", (status, kwargs.get("merged_id"), kwargs.get("session"))))
        self.note = kwargs.get("note")


class FakeWriter:
    def __init__(self, fail_insert: bool = False) -> None:
        self.fail_insert = fail_insert
        self.inserted: list[tuple[str, dict[str, Any]]] = []
        self.linked: list[tuple[str, int, Any]] = []

    def insert_record(self, table_name: str, data: dict[str, Any]) -> SavedRecord:
        if self.fail_insert:
            raise RuntimeError("insert failed")
        self.inserted.append((table_name, data))
        return SavedRecord(42, [])

    def link_jurisdictions(self, table_name: str, record_id: int, value: Any) -> list[str]:
        self.linked.append((table_name, record_id, value))
        return []

    def link_themes(self, table_name: str, record_id: int, value: Any) -> list[str]:
        return self.link_jurisdictions(table_name, record_id, value)


def _default_moderation(suggestions: FakeSuggestions, writer: FakeWriter | MainDBWriter) -> ModerationService:
    return ModerationService(
        suggestions,  # type: ignore[arg-type]
        CaseAnalysisStore(),
        writer_factory=lambda: writer,  # type: ignore[arg-type, return-value]
        nocodb_factory=lambda: pytest.fail("default categories do not use NocoDB"),
    )


class TestDefaultCategoryDecisions:
    def test_approve_inserts_without_reserved_fields_then_marks_in_the_locked_session(self) -> None:
        suggestions = FakeSuggestions(
            {
                "entry_into_force": "2019-01-01",
                "official_title": "PIL Act",
                "jurisdiction": "CHE",
                "submitter_email": "someone@example.com",
                "category": "domestic_instrument",
            }
        )
        writer = FakeWriter()

        saved = _default_moderation(suggestions, writer).approve(category_for_slug("domestic-instruments"), 3, MODERATOR)

        assert saved == SavedRecord(42, [])
        assert suggestions.note is None
        table_name, record = writer.inserted[0]
        assert table_name == "Domestic_Instruments"
        assert record == {
            "entry_into_force": "2019-01-01",
            "official_title": "PIL Act",
            "date_year_of_entry_into_force": "2019",
        }
        assert writer.linked == [("Domestic_Instruments", 42, "CHE")]
        assert suggestions.calls == [
            ("lock", "domestic_instruments"),
            ("mark", ("approved", 42, "locked-session")),
            ("commit", "domestic_instruments"),
        ]

    def test_failed_insert_records_no_decision(self) -> None:
        suggestions = FakeSuggestions({"title": "A book"})

        with pytest.raises(RuntimeError, match="insert failed"):
            _default_moderation(suggestions, FakeWriter(fail_insert=True)).approve(LITERATURE, 3, MODERATOR)

        assert suggestions.calls == [("lock", "literature")]

    def test_a_suggested_edit_creates_no_second_record_but_can_be_rejected(self) -> None:
        suggestions = FakeSuggestions({"edit_entity_id": "LIT-12", "title": "Corrected title"})
        writer = FakeWriter()
        moderation = _default_moderation(suggestions, writer)

        with pytest.raises(SuggestedEditError, match="LIT-12"):
            moderation.approve(LITERATURE, 3, MODERATOR)

        assert writer.inserted == []
        assert suggestions.calls == [("lock", "literature")]
        moderation.reject(LITERATURE, 3, MODERATOR)
        assert ("mark", ("rejected", None, "locked-session")) in suggestions.calls

    def test_already_decided_suggestion_is_not_inserted(self) -> None:
        writer = FakeWriter()

        with pytest.raises(SuggestionAlreadyModeratedError):
            _default_moderation(FakeSuggestions({"title": "A book"}, decided="approved"), writer).approve(
                LITERATURE, 3, MODERATOR
            )

        assert writer.inserted == []

    @pytest.mark.parametrize("slug", ["feedback", "generic", "nonsense"])
    def test_unknown_category(self, slug: str) -> None:
        with pytest.raises(UnknownCategoryError):
            category_for_slug(slug)

    def test_categories_without_a_normalizer_keep_the_record(self) -> None:
        writer = FakeWriter()

        _default_moderation(FakeSuggestions({"entry_into_force": "2019-01-01"}), writer).approve(LITERATURE, 3, MODERATOR)

        assert writer.inserted == [("Literature", {"entry_into_force": "2019-01-01"})]


FIELDS_WITHOUT_DESTINATION = {
    "court-decisions": {"date_publication"},
}
"""Accepted fields that approval cannot save and reports to the moderator instead."""


class TestUnsavedFields:
    """Approval names the submitted fields that did not reach CoLD."""

    @pytest.fixture
    def writer(self) -> Iterator[MainDBWriter]:
        engine = sa.create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        metadata = sa.MetaData()
        sa.Table("Literature", metadata, sa.Column("id", sa.Integer, primary_key=True), sa.Column("Title", sa.Text))
        sa.Table(
            "Domestic_Instruments",
            metadata,
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("Official_Title", sa.Text),
        )
        themes = sa.Table("Themes", metadata, sa.Column("id", sa.Integer, primary_key=True), sa.Column("Theme", sa.Text))
        sa.Table(
            "_nc_m2m_Themes_Literature",
            metadata,
            sa.Column("Literature_id", sa.Integer),
            sa.Column("Themes_id", sa.Integer),
        )
        sa.Table(
            "_nc_m2m_Domestic_Instru_Themes",
            metadata,
            sa.Column("Domestic_Instruments_id", sa.Integer),
            sa.Column("Themes_id", sa.Integer),
        )
        jurisdictions = sa.Table(
            "Jurisdictions",
            metadata,
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("Name", sa.Text),
            sa.Column("Alpha_3_Code", sa.Text),
        )
        sa.Table(
            "_nc_m2m_Jurisdictions_Literature",
            metadata,
            sa.Column("Literature_id", sa.Integer),
            sa.Column("Jurisdictions_id", sa.Integer),
        )
        metadata.create_all(engine)
        with engine.begin() as connection:
            connection.execute(
                jurisdictions.insert(),
                [
                    {"id": 5, "Name": "Switzerland", "Alpha_3_Code": "CHE"},
                    {"id": 6, "Name": "Moldova, Republic of", "Alpha_3_Code": "MDA"},
                ],
            )
            connection.execute(themes.insert(), [{"id": 8, "Theme": "Arbitration"}, {"id": 9, "Theme": "Rules of law"}])
        writer = MainDBWriter(engine)
        writer.metadata = sa.MetaData()
        yield writer
        engine.dispose()

    @pytest.mark.parametrize(
        ("submitted", "unsaved", "links"),
        [
            ({"jurisdiction": "Switzerland"}, [], [5]),
            ({"theme": None, "jurisdiction": " "}, [], []),
            ({"theme": ",", "jurisdiction": " , "}, [], []),
            ({"theme": "Party autonomy"}, ["Theme (Party autonomy)"], []),
            (
                {"theme": "Party autonomy", "jurisdiction": "Atlantis"},
                ["Jurisdiction (Atlantis)", "Theme (Party autonomy)"],
                [],
            ),
            ({"jurisdiction": "Switzerland, Atlantis, Utopia"}, ["Jurisdiction (Atlantis, Utopia)"], [5]),
            ({"jurisdiction": "Moldova, Republic of"}, [], [6]),
            ({"jurisdiction": "CHE, mda"}, [], [5, 6]),
            ({"submitter_comments": "Please add"}, [], []),
        ],
    )
    def test_reports_what_was_not_saved(
        self, writer: MainDBWriter, submitted: dict[str, Any], unsaved: list[str], links: list[int]
    ) -> None:
        suggestions = FakeSuggestions({"title": "A book", **submitted})

        saved = _default_moderation(suggestions, writer).approve(LITERATURE, 3, MODERATOR)

        assert saved == SavedRecord(1, unsaved)
        assert suggestions.note == (f"Not saved: {', '.join(unsaved)}" if unsaved else None)
        with writer.engine.connect() as connection:
            linked = connection.scalars(sa.text('SELECT "Jurisdictions_id" FROM "_nc_m2m_Jurisdictions_Literature"'))
            assert list(linked) == links

    @pytest.mark.parametrize(
        ("slug", "submitted", "link_table", "unsaved", "links"),
        [
            ("literature", {"theme": "Rules of Law"}, "_nc_m2m_Themes_Literature", [], [9]),
            ("literature", {"theme": "Arbitration, Rules of law"}, "_nc_m2m_Themes_Literature", [], [8, 9]),
            ("literature", {"theme": "Arbitrations"}, "_nc_m2m_Themes_Literature", ["Theme (Arbitrations)"], []),
            (
                "domestic-instruments",
                {"themes": ["arbitration", "arbitration"]},
                "_nc_m2m_Domestic_Instru_Themes",
                [],
                [8],
            ),
            (
                "domestic-instruments",
                {"themes": ["Arbitration", "Contracts"]},
                "_nc_m2m_Domestic_Instru_Themes",
                ["Themes (Contracts)"],
                [8],
            ),
            ("domestic-instruments", {"themes": ["", " "]}, "_nc_m2m_Domestic_Instru_Themes", [], []),
        ],
    )
    def test_links_only_existing_themes(
        self,
        writer: MainDBWriter,
        slug: str,
        submitted: dict[str, Any],
        link_table: str,
        unsaved: list[str],
        links: list[int],
    ) -> None:
        title = {"title": "A book"} if slug == "literature" else {"official_title": "An act"}
        suggestions = FakeSuggestions({**title, **submitted})

        saved = _default_moderation(suggestions, writer).approve(category_for_slug(slug), 3, MODERATOR)

        assert saved == SavedRecord(1, unsaved)
        with writer.engine.connect() as connection:
            assert list(connection.scalars(sa.text(f'SELECT "Themes_id" FROM "{link_table}"'))) == links
            assert connection.scalar(sa.text('SELECT count(*) FROM "Themes"')) == 2

    def test_a_failed_link_is_reported_without_undoing_the_approval(self) -> None:
        class FailingLink(FakeWriter):
            @override
            def link_jurisdictions(self, table_name: str, record_id: int, value: Any) -> list[str]:
                raise RuntimeError("link failed")

        suggestions = FakeSuggestions({"title": "A book", "jurisdiction": "Switzerland, France"})

        saved = _default_moderation(suggestions, FailingLink()).approve(LITERATURE, 3, MODERATOR)

        assert saved == SavedRecord(42, ["Jurisdiction (Switzerland, France)"])
        assert ("mark", ("approved", 42, "locked-session")) in suggestions.calls

    @pytest.mark.parametrize(("path", "schema"), [(route[0], route[4]) for route in _TYPED_SUGGESTION_ROUTES])
    def test_every_accepted_field_has_a_destination_or_is_known_to_have_none(self, path: str, schema: type[BaseModel]) -> None:
        category = category_for_slug(path.strip("/"))
        assert category.target_table is not None
        destinations = set(MainDBWriter.COLUMN_MAPPINGS[category.target_table])
        if category.target_table in MainDBWriter.JURISDICTION_LINKS:
            destinations.update(JURISDICTION_PAYLOAD_KEYS)
        if category.target_table in MainDBWriter.THEME_LINKS:
            destinations.update(THEME_PAYLOAD_KEYS)

        without_destination = schema.model_fields.keys() - destinations - RESERVED_PAYLOAD_FIELDS

        assert without_destination == FIELDS_WITHOUT_DESTINATION.get(category.slug, set())


class FakeModeration:
    def __init__(self, error: Exception | None = None, unsaved_fields: list[str] | None = None) -> None:
        self.error = error
        self.unsaved_fields = unsaved_fields or []

    def approve(self, category: Any, suggestion_id: int, moderator: str) -> SavedRecord:
        if self.error:
            raise self.error
        return SavedRecord(42, self.unsaved_fields)

    def reject(self, category: Any, suggestion_id: int, moderator: str) -> None:
        if self.error:
            raise self.error


EDITOR = {"https://cold.global/email": MODERATOR}


class TestDecisionRoutes:
    @pytest.mark.parametrize("route", [approve_suggestion, reject_suggestion])
    @pytest.mark.parametrize(
        ("error", "status_code"),
        [
            (SuggestionNotFoundError("missing"), 404),
            (SuggestionAlreadyModeratedError("approved"), 409),
            (AnalysisUnfinishedError("draft"), 409),
            (SuggestedEditError("LIT-12"), 409),
            (RuntimeError("boom"), 500),
        ],
    )
    def test_errors_map_to_status_codes(self, route: Callable[..., Any], error: Exception, status_code: int) -> None:
        with pytest.raises(HTTPException) as exc:
            route("literature", 1, user=EDITOR, moderation=FakeModeration(error))
        assert exc.value.status_code == status_code

    @pytest.mark.parametrize(
        ("error", "status_code"),
        [
            (SuggestionNotFoundError("missing"), 404),
            (PendingDecisionWriteError(), 409),
            (RuntimeError("boom"), 500),
        ],
    )
    def test_delete_errors_map_to_status_codes(self, error: Exception, status_code: int) -> None:
        analyses = MagicMock()
        analyses.delete.side_effect = error
        with pytest.raises(HTTPException) as exc:
            delete_suggestion("case-analyzer", 1, EDITOR, analyses)
        assert exc.value.status_code == status_code

    @pytest.mark.parametrize("route", [approve_suggestion, reject_suggestion])
    def test_feedback_is_not_a_suggestion_category(self, route: Callable[..., Any]) -> None:
        with pytest.raises(HTTPException) as exc:
            route("feedback", 1, user=EDITOR, moderation=FakeModeration())
        assert exc.value.status_code == 404

    def test_success(self) -> None:
        result = approve_suggestion("literature", 1, user=EDITOR, moderation=FakeModeration())  # type: ignore[arg-type]
        assert result.status == "success"

    def test_approval_names_the_unsaved_fields(self) -> None:
        moderation = FakeModeration(unsaved_fields=["Date Publication", "Theme (Contracts)"])

        result = approve_suggestion("literature", 1, user=EDITOR, moderation=moderation)  # type: ignore[arg-type]

        assert result.status == "partial"
        assert "not saved: Date Publication, Theme (Contracts). Check record 42 in NocoDB" in result.message

    def test_approving_a_case_analysis_does_not_claim_an_unconfirmed_addition_failed(self) -> None:
        moderation = FakeModeration(unsaved_fields=["Official Source (PDF)"])

        result = approve_suggestion("case-analyzer", 1, user=EDITOR, moderation=moderation)  # type: ignore[arg-type]

        assert result.status == "partial"
        assert "these may be missing: Official Source (PDF). Check record 42 in NocoDB" in result.message
        assert "not saved" not in result.message
