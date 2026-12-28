from typing import Any

import pytest

from app.services.search_index import MAX_QUERY_WORDS, SearchIndex, SearchPage, SearchRecord, provision_texts


def _record(
    source_table: str, cold_id: str, result_date: str | None = None, provisions: str = "", **fields: Any
) -> SearchRecord:
    return SearchRecord(
        source_table=source_table,
        record_id=abs(hash(cold_id)),
        complete_record={"cold_id": cold_id, **fields},
        result_date=result_date,
        provisions=provisions,
    )


def _decision(cold_id: str, title: str, jurisdictions: str = "Switzerland", **fields: Any) -> SearchRecord:
    return _record("Court Decisions", cold_id, case_title=title, jurisdictions=jurisdictions, **fields)


def _answer(cold_id: str, answer: str, jurisdictions: str = "Switzerland") -> SearchRecord:
    question = "Is a tacit choice of law recognized?"
    return _record("Answers", cold_id, question=question, answer=answer, jurisdictions=jurisdictions, themes="Tacit choice")


def _ids(page: SearchPage) -> list[str]:
    return [hit.complete_record["cold_id"] for hit in page.hits]


@pytest.fixture(scope="module")
def index() -> SearchIndex:
    return SearchIndex(
        [
            _decision(
                "CD-GBR-1", "Vita Food Products v Unus Shipping", "United Kingdom", case_rank="3", result_date="1939-01-30"
            ),
            _decision("CD-GBR-2", "Regazzoni v Sethia", "United Kingdom", abstract="Cites Vita Food Products v Unus Shipping."),
            _decision("CD-CHE-3", "Müller gegen Société Générale", themes="Party autonomy", result_date="2001-05-02"),
            _decision("CD-FRA-4", "Mandatory rules and dépeçage", "France", result_date="2015-05-02"),
            _record(
                "Domestic Instruments",
                "DI-CHE-5",
                title_in_english="Private International Law Act",
                jurisdictions="Switzerland",
                provisions="Art. 116 The contract is governed by the law chosen by the parties.",
            ),
            _answer("CHE_1", "Yes"),
            _answer("AFG_1", "No data", "Afghanistan"),
        ]
    )


class TestSearch:
    def test_an_exact_title_comes_first_even_for_a_low_ranked_decision(self, index: SearchIndex):
        assert _ids(index.search("Vita Food Products v Unus Shipping"))[0] == "CD-GBR-1"

    def test_a_cold_id_finds_its_record(self, index: SearchIndex):
        assert _ids(index.search("CD-CHE-3"))[0] == "CD-CHE-3"

    @pytest.mark.parametrize("query", ["Muller Societe Generale", "müller société générale"])
    def test_accents_and_case_are_ignored(self, index: SearchIndex, query: str):
        assert _ids(index.search(query))[0] == "CD-CHE-3"

    def test_a_misspelled_word_is_corrected_and_reported(self, index: SearchIndex):
        page = index.search("mandatry rules")
        assert _ids(page)[0] == "CD-FRA-4"
        assert page.corrected_query == "mandatory rules"

    def test_a_known_word_is_not_corrected(self, index: SearchIndex):
        assert index.search("mandatory rules").corrected_query is None

    def test_a_jurisdiction_alias_finds_its_records(self, index: SearchIndex):
        assert set(_ids(index.search("UK"))) == {"CD-GBR-1", "CD-GBR-2"}

    def test_the_text_of_provisions_belongs_to_the_instrument(self, index: SearchIndex):
        assert _ids(index.search("contract governed by the law chosen"))[0] == "DI-CHE-5"

    def test_answers_without_data_come_last(self, index: SearchIndex):
        assert _ids(index.search("tacit choice recognized")) == ["CHE_1", "AFG_1"]

    def test_a_quoted_phrase_must_match_exactly(self, index: SearchIndex):
        assert _ids(index.search('"rules mandatory"')) == []

    @pytest.mark.parametrize("query", ['"', "NEAR(", "case_title:*", "a AND OR NOT", "()", "'; --", "*", "\x00", "%"])
    def test_query_syntax_is_treated_as_text(self, index: SearchIndex, query: str):
        index.search(query)

    def test_only_the_first_words_of_a_long_query_are_looked_up(self, index: SearchIndex, monkeypatch: pytest.MonkeyPatch):
        looked_up: list[str] = []
        monkeypatch.setattr(index, "_correct", looked_up.append)
        index.search(" ".join(f"xqzz{letter * 3}" for letter in "abcdefghij") + " xqzzvwk" * 5000)
        assert len(looked_up) == MAX_QUERY_WORDS

    def test_unknown_words_find_nothing(self, index: SearchIndex):
        assert index.search("xqzzvwk").total_matches == 0


class TestFiltersAndPages:
    def test_filters_narrow_the_results(self, index: SearchIndex):
        page = index.search("choice of law", tables=["Answers"], jurisdictions=["Switzerland"], themes=["Tacit choice"])
        assert _ids(page) == ["CHE_1"]

    def test_pages_split_the_same_ranking(self, index: SearchIndex):
        everything = _ids(index.search("Vita Food Products"))
        first = index.search("Vita Food Products", page=1, page_size=1)
        second = index.search("Vita Food Products", page=2, page_size=1)
        assert _ids(first) + _ids(second) == everything[:2]
        assert first.total_matches == len(everything)

    def test_dates_sort_newest_first(self, index: SearchIndex):
        dates = [hit.result_date for hit in index.search("Switzerland", sort_by_date=True).hits if hit.result_date]
        assert dates == sorted(dates, reverse=True)


def test_provisions_are_grouped_by_instrument():
    provisions = [
        {
            "cold_id": "DI-CHE-5 Art. 116",
            "article": "Art. 116",
            "full_text_of_the_provision_english_translation": "Chosen law",
            "id": 1,
        },
        {
            "cold_id": "DI-CHE-5 Art. 117",
            "article": "Art. 117",
            "full_text_of_the_provision_english_translation": None,
            "id": 2,
        },
        {"cold_id": "RI-Rom-5 Art. 3", "title_of_the_provision": "Freedom of choice", "id": 3},
    ]
    assert provision_texts(provisions) == {
        "DI-CHE-5": "Art. 116\nChosen law\nArt. 117",
        "RI-Rom-5": "Freedom of choice",
    }
