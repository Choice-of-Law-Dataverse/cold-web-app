import asyncio
from datetime import date
from typing import Any

import pytest

from app.services import search as search_module
from app.services.search import SearchService
from app.services.search_index import SearchIndex, SearchRecord
from app.services.search_index_store import SearchIndexStore

RECORD = SearchRecord("Court Decisions", 7, {"cold_id": "CD-CHE-7", "case_title": "Mandatory rules"}, "2020-01-01")


def _failing_load() -> list[SearchRecord]:
    raise RuntimeError("database is down")


class TestSearchIndexStore:
    def test_starts_without_an_index(self):
        assert SearchIndexStore().current is None

    def test_a_failed_or_empty_load_keeps_the_previous_index(self):
        store = SearchIndexStore()
        store.refresh(lambda: [RECORD])
        loaded = store.current
        store.refresh(_failing_load)
        store.refresh(list)
        assert loaded is not None
        assert store.current is loaded

    def test_keep_fresh_loads_again_after_a_failure(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setattr("app.services.search_index_store.REFRESH_INTERVAL_SECONDS", 0)
        store = SearchIndexStore()
        attempts = 0

        def load() -> list[SearchRecord]:
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise RuntimeError("database is down")
            if attempts == 3:
                raise asyncio.CancelledError
            return [RECORD]

        with pytest.raises(asyncio.CancelledError):
            asyncio.run(store.keep_fresh(load))
        assert store.current is not None


class _RecordingDatabase:
    """Answers the search listing, its count and the provision tables, and counts the queries."""

    def __init__(self) -> None:
        self.queries = 0

    def execute_query(self, query: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        self.queries += 1
        if "total_matches" in query:
            return [{"total_matches": 1}]
        if "search_all_v2" in query:
            return [
                {
                    "source_table": "Domestic Instruments",
                    "id": 5,
                    "complete_record": {"cold_id": "DI-CHE-5", "title_in_english": "Private International Law Act"},
                    "rank": 1.0,
                    "result_date": date(1987, 12, 18),
                }
            ]
        if "domestic_legal_provisions" in query:
            return [{"record_id": 1, "complete_record": {"cold_id": "DI-CHE-5 Art. 116", "article": "Art. 116"}}]
        return []


@pytest.fixture
def service() -> SearchService:
    service = SearchService()
    service.db = _RecordingDatabase()  # type: ignore[assignment]
    return service


@pytest.fixture
def store(monkeypatch: pytest.MonkeyPatch) -> SearchIndexStore:
    store = SearchIndexStore()
    monkeypatch.setattr(search_module, "search_index_store", store)
    return store


class TestSearchService:
    def test_searchable_records_carry_their_provisions(self, service: SearchService):
        [record] = service.searchable_records()
        assert (record.source_table, record.record_id, record.result_date) == ("Domestic Instruments", 5, "1987-12-18")
        assert record.provisions == "Art. 116"

    def test_uses_the_index_once_it_is_loaded(self, service: SearchService, store: SearchIndexStore):
        store.current = SearchIndex([RECORD])
        response = service.full_text_search("mandatry rules")
        assert service.db.queries == 0  # type: ignore[attr-defined]
        assert response["corrected_query"] == "mandatory rules"
        assert response["total_matches"] == 1
        assert response["results"][0]["id"] == "CD-CHE-7"
        assert response["results"][0]["result_date"] == "2020-01-01"

    @pytest.mark.parametrize("term", [None, "", "  "])
    def test_browsing_without_a_term_uses_the_database(self, service: SearchService, store: SearchIndexStore, term: str | None):
        store.current = SearchIndex([RECORD])
        assert service.full_text_search(term)["results"][0]["id"] == "DI-CHE-5"

    def test_falls_back_to_the_database_before_the_first_load(self, service: SearchService, store: SearchIndexStore):
        response = service.full_text_search("private law")
        assert response["results"][0]["id"] == "DI-CHE-5"
        assert response["corrected_query"] is None
