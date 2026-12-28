"""Tests for what each stage of a case analysis stores and refuses."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import pytest
import sqlalchemy as sa

from app.auth import EMAIL_CLAIM
from app.services.case_analysis_store import AnalysisSubmittedError, CaseAnalysisStore
from app.services.suggestions import SuggestionNotFoundError

AUTHOR = "author@example.com"
THEMES = {"themes": ["Contracts"]}

AUTHOR_CHANGES: list[Callable[[CaseAnalysisStore], Any]] = [
    lambda store: store.start(1, resume=True),
    lambda store: store.save_step(1, "abstract", {"abstract": "Late result"}),
    lambda store: store.complete(1),
    lambda store: store.fail(1, {"message": "Late failure"}),
    lambda store: store.submit(1, {"abstract": "Late edit"}),
]
AUTHOR_CHANGE_IDS = ["start", "save_step", "complete", "fail", "submit"]
ALL_CHANGES: list[Callable[[CaseAnalysisStore], Any]] = [*AUTHOR_CHANGES, lambda store: store.delete(1)]


class TestCaseAnalysisStore:
    @pytest.fixture
    def store(self, case_analyzer_table: tuple[sa.Engine, sa.Table]) -> CaseAnalysisStore:
        return CaseAnalysisStore(case_analyzer_table[1])

    @pytest.fixture
    def insert(self, case_analyzer_table: tuple[sa.Engine, sa.Table]) -> Callable[..., None]:
        engine, table = case_analyzer_table

        def insert_row(**values: Any) -> None:
            with engine.begin() as connection:
                connection.execute(table.insert().values(**{"id": 1, "data": {}, "user_email": AUTHOR, **values}))

        return insert_row

    @staticmethod
    def _read(store: CaseAnalysisStore) -> dict[str, Any]:
        record = store.get(1)
        assert record is not None
        return record

    def test_an_uploaded_draft_belongs_to_its_author(self, store: CaseAnalysisStore) -> None:
        user = {EMAIL_CLAIM: AUTHOR, "name": "Ada"}

        assert store.create_draft("decision.pdf", "https://storage.example/a1.pdf", user) == 1

        record = self._read(store)
        assert (record["user_email"], record["username"], record["moderation_status"]) == (AUTHOR, "Ada", "draft")
        assert record["data"]["file_name"] == "decision.pdf"
        assert record["data"]["pdf_url"] == "https://storage.example/a1.pdf"

    @pytest.mark.parametrize("status", ["pending", "approved", "rejected"])
    @pytest.mark.parametrize("change", AUTHOR_CHANGES, ids=AUTHOR_CHANGE_IDS)
    def test_a_submitted_analysis_cannot_be_changed_by_its_author(
        self,
        store: CaseAnalysisStore,
        insert: Callable[..., None],
        change: Callable[[CaseAnalysisStore], Any],
        status: str,
    ) -> None:
        insert(moderation_status=status, submitted_data={"abstract": "Reviewed"}, analyzer={"theme_classification": THEMES})
        before = self._read(store)

        with pytest.raises(AnalysisSubmittedError, match=status):
            change(store)

        assert self._read(store) == before

    @pytest.mark.parametrize("change", ALL_CHANGES, ids=[*AUTHOR_CHANGE_IDS, "delete"])
    def test_a_missing_analysis_is_reported(self, store: CaseAnalysisStore, change: Callable[[CaseAnalysisStore], Any]) -> None:
        with pytest.raises(SuggestionNotFoundError):
            change(store)

    @pytest.mark.parametrize("status", [None, "draft", "analyzing", "completed", "failed"])
    def test_an_open_analysis_can_run_again(
        self, store: CaseAnalysisStore, insert: Callable[..., None], status: str | None
    ) -> None:
        insert(moderation_status=status)

        store.start(1, resume=False)

        assert self._read(store)["moderation_status"] == "analyzing"

    @pytest.mark.parametrize(("resume", "kept"), [(True, {"theme_classification": THEMES}), (False, {})])
    def test_only_a_resumed_run_continues_from_earlier_results(
        self, store: CaseAnalysisStore, insert: Callable[..., None], resume: bool, kept: dict[str, Any]
    ) -> None:
        jurisdiction = {"precise_jurisdiction": "Switzerland"}
        insert(analyzer={"jurisdiction": jurisdiction, "theme_classification": THEMES}, moderation_status="failed")

        results = store.start(1, resume=resume)

        assert results == {"jurisdiction": jurisdiction, **kept}
        assert self._read(store)["analyzer"] == results

    def test_a_chosen_jurisdiction_replaces_the_detected_one(
        self, store: CaseAnalysisStore, insert: Callable[..., None]
    ) -> None:
        insert(analyzer={"jurisdiction": {"precise_jurisdiction": "Switzerland"}})

        store.start(1, resume=True, jurisdiction={"precise_jurisdiction": "India", "user_confirmed": True})

        assert self._read(store)["analyzer"]["jurisdiction"] == {"precise_jurisdiction": "India", "user_confirmed": True}

    def test_the_citation_column_follows_the_citation_step(self, store: CaseAnalysisStore, insert: Callable[..., None]) -> None:
        insert(case_citation="old citation", analyzer={"theme_classification": THEMES})
        citation = {"case_citation": "  4A_305/2025  ", "confidence": "medium"}

        store.save_step(1, "case_citation", citation)
        store.save_step(1, "abstract", {"abstract": "Text"})

        record = self._read(store)
        assert record["case_citation"] == "4A_305/2025"
        assert record["analyzer"] == {
            "theme_classification": THEMES,
            "case_citation": citation,
            "abstract": {"abstract": "Text"},
        }

        store.save_step(1, "case_citation", {"case_citation": "NA", "confidence": "low"})

        record = self._read(store)
        assert record["case_citation"] is None
        assert record["analyzer"]["case_citation"] == {"case_citation": "NA", "confidence": "low"}

    def test_a_failed_run_keeps_its_results(self, store: CaseAnalysisStore, insert: Callable[..., None]) -> None:
        insert(analyzer={"theme_classification": THEMES}, moderation_status="analyzing")

        store.fail(1, {"message": "Stopped"})

        record = self._read(store)
        assert record["moderation_status"] == "failed"
        assert record["analyzer"] == {"theme_classification": THEMES, "error": {"message": "Stopped"}}

    def test_submitting_hands_over_the_reviewed_text_without_the_document_text(
        self, store: CaseAnalysisStore, insert: Callable[..., None]
    ) -> None:
        insert(data={"file_name": "decision.pdf", "full_text": "Long text"}, moderation_status="completed")

        store.submit(1, {"abstract": "Reviewed"})

        record = self._read(store)
        assert record["moderation_status"] == "pending"
        assert record["payload"] == record["submitted_data"] == {"abstract": "Reviewed"}
        assert record["data"] == {"file_name": "decision.pdf"}

    @pytest.mark.parametrize(
        ("values", "citation"),
        [
            ({"case_citation": "Column", "submitted_data": {"case_citation": "Submitted"}}, "Submitted"),
            ({"case_citation": "Column", "submitted_data": {"case_citation": ["BGE 1"]}}, "Column"),
            ({"submitted_data": {"case_citation": ["BGE 1"]}, "analyzer": {"case_citation": 7}}, None),
            ({"submitted_data": {"case_citation": " "}, "analyzer": {"case_citation": "Extracted"}}, "Extracted"),
            ({"submitted_data": {"case_citation": "Submitted"}, "analyzer": {"case_citation": "Extracted"}}, "Submitted"),
            ({"analyzer": {"case_citation": {"case_citation": "Extracted"}}}, "Extracted"),
            ({"analyzer": {"case_citation": "Extracted"}}, "Extracted"),
            ({"data": {"case_citation": "Uploaded"}}, "Uploaded"),
            ({}, None),
        ],
    )
    def test_an_author_recognizes_an_analysis_by_its_most_reviewed_citation(
        self, store: CaseAnalysisStore, insert: Callable[..., None], values: dict[str, Any], citation: str | None
    ) -> None:
        insert(**values)

        assert [summary["case_citation"] for summary in store.list_for_author(AUTHOR)] == [citation]
        assert [record["case_citation"] for record in store.list_analyses()] == [citation]
        assert store.list_for_author("other@example.com") == []

    def test_lists_the_newest_first_and_only_pending_on_request(
        self, store: CaseAnalysisStore, insert: Callable[..., None]
    ) -> None:
        for number, status in enumerate(["pending", "approved", "pending", None], start=1):
            insert(id=number, moderation_status=status, created_at=datetime(2026, 1, number, tzinfo=UTC))

        assert [record["id"] for record in store.list_analyses()] == [4, 3, 2, 1]
        assert [record["id"] for record in store.list_analyses(pending_only=True)] == [3, 1]

    def test_lists_the_extracted_citation_when_the_column_is_empty(
        self, store: CaseAnalysisStore, insert: Callable[..., None]
    ) -> None:
        insert(case_citation=None, analyzer={"case_citation": {"case_citation": "BGE 140 III 473"}})

        assert [record["case_citation"] for record in store.list_analyses()] == ["BGE 140 III 473"]

    def test_a_column_without_an_object_does_not_break_the_list(
        self, store: CaseAnalysisStore, insert: Callable[..., None]
    ) -> None:
        insert(case_citation=None, analyzer=["x"], submitted_data="junk", data=["y"])
        insert(id=2, case_citation="BGE 140 III 473")

        records = {record["id"]: record for record in store.list_analyses()}

        assert records[1]["payload"] == {}
        assert records[1]["case_citation"] is None
        assert records[2]["case_citation"] == "BGE 140 III 473"

    def test_deletes_only_the_chosen_analysis(self, store: CaseAnalysisStore, insert: Callable[..., None]) -> None:
        insert()
        insert(id=2)

        store.delete(1)

        assert [record["id"] for record in store.list_analyses()] == [2]
