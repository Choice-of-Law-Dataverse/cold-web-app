import json
from collections.abc import Mapping, Sequence
from typing import Any

import pytest

from app.services.search import SearchService
from app.services.search_query import (
    KNOWN_WORDS_SQL,
    MAX_QUERY_WORDS,
    MAX_WORD_LENGTH,
    RANKED_SEARCH_SQL,
    SIMILAR_WORDS_SQL,
    ParsedQuery,
    parse_query,
)

WORDS = {"mandatory": 40, "rules": 60, "singapore": 9, "vita": 1, "food": 2, "party": 80, "parts": 3}


class _Vocabulary:
    def __init__(self) -> None:
        self.looked_up: list[str] = []

    def known(self, words: Sequence[str]) -> Mapping[str, tuple[bool, bool]]:
        self.looked_up += words
        return {word: (word in WORDS, any(known.startswith(word) for known in WORDS)) for word in words}

    def of_length(self, shortest: int, longest: int) -> Mapping[str, int]:
        return {word: records for word, records in WORDS.items() if shortest <= len(word) <= longest}


def _parse(query: str) -> ParsedQuery:
    return parse_query(query, _Vocabulary())


def _literals(query: str) -> list[str]:
    return [term.literal for term in _parse(query).terms]


class TestParseQuery:
    def test_a_misspelled_word_is_corrected_and_reported(self):
        parsed = _parse("Mandatry rules")
        assert [term.literal for term in parsed.terms] == ["mandatory", "rules"]
        assert parsed.corrected_query == "mandatory rules"

    def test_a_known_word_is_not_corrected(self):
        assert _parse("mandatory rules").corrected_query is None

    def test_an_unfinished_word_is_completed_rather_than_corrected(self):
        parsed = _parse("singap")
        assert parsed.terms[0].prefix
        assert parsed.corrected_query is None

    def test_a_quoted_phrase_is_one_uncorrected_term(self):
        parsed = _parse('"mandatry rules"')
        assert [term.alternatives for term in parsed.terms] == [("mandatry rules",)]
        assert parsed.corrected_query is None

    def test_a_jurisdiction_is_found_by_its_other_names(self):
        [term] = _parse("UK").terms
        assert term.jurisdiction == "united kingdom"
        assert "british" in term.alternatives
        assert term.required

    def test_an_alias_that_is_a_common_word_is_not_looked_up_in_the_text(self):
        [term] = _parse("US").terms
        assert term.jurisdiction == "united states of america"
        assert "us" not in term.alternatives

    def test_synonyms_share_one_term(self):
        [term] = _parse("ordre public").terms
        assert {"public policy", "ordre public"} <= set(term.alternatives)
        assert term.literal == "ordre public"

    def test_an_article_and_its_number_belong_together(self):
        [term] = _parse("Art. 116").terms
        assert term.pinpoint
        assert "article 116" in term.alternatives

    def test_accents_and_stop_words_are_dropped(self):
        assert _literals("the Dépeçage of rules") == ["depecage", "rules"]

    def test_the_name_leaves_out_versus(self):
        assert _parse("Vita Food v Rules").name == "vita food rules"

    @pytest.mark.parametrize("query", ['"Vita Food v Rules"', '"Vita Food vs. Rules"'])
    def test_a_quoted_case_name_leaves_out_versus(self, query: str):
        assert [term.alternatives for term in _parse(query).terms] == [("vita food rules",)]

    def test_a_quoted_phrase_is_required_even_when_repeated_without_quotes(self):
        assert [(term.literal, term.required) for term in _parse('"rules" rules party').terms] == [
            ("rules", True),
            ("party", False),
        ]

    @pytest.mark.parametrize("query", ["absence of choice", "did not choose", "not chosen", "no choice of law"])
    def test_a_missing_choice_is_not_looked_up_as_any_choice(self, query: str):
        [term] = _parse(query).terms
        assert term.alternatives == ("absence of choice", "absence of a choice", "failure to choose")

    @pytest.mark.parametrize("query", ["section 3", "Sec. 3", "s 3"])
    def test_a_section_is_not_looked_up_as_a_bare_number(self, query: str):
        [term] = _parse(query).terms
        assert term.alternatives == ("section 3", "sec 3")

    def test_initials_of_a_jurisdiction_are_understood_but_not_looked_up(self):
        [term] = _parse("U.S.").terms
        assert term.jurisdiction == "united states of america"
        assert "u s" not in term.alternatives

    def test_a_name_with_a_possessive_is_looked_up(self):
        [term] = _parse("Chinese").terms

        assert "people s republic of china" in term.alternatives

    def test_the_number_of_rome_i_does_not_find_every_mention_of_rome(self):
        assert _parse("Rome I").terms[0].alternatives == ("rome i", "593 2008")
        assert _parse("593/2008").terms[0].alternatives == ("593 2008",)

    def test_a_correction_is_shown_where_the_word_was_typed(self):
        assert _parse('"mandatry rules" mandatry').corrected_query == '"mandatry rules" mandatory'

    def test_only_the_first_words_of_a_long_query_are_looked_up(self):
        vocabulary = _Vocabulary()
        parse_query(" ".join(f"xqzz{number}" for number in range(5000)), vocabulary)
        assert len(vocabulary.looked_up) == MAX_QUERY_WORDS

    @pytest.mark.parametrize("query", ["x" * 5000, f'"{"x" * 5000}"'])
    def test_a_word_too_long_for_the_database_is_cut(self, query: str):
        parsed = _parse(query)
        assert [term.literal for term in parsed.terms] == ["x" * MAX_WORD_LENGTH]
        assert parsed.name == "x" * MAX_WORD_LENGTH

    @pytest.mark.parametrize("query", ['"', "()", "'; --", "*", "\x00", "%", "&|!", "what is the"])
    def test_a_query_without_words_has_no_terms(self, query: str):
        assert _parse(query).terms == []


class _Database:
    """Answers the ranked search with the given rows and records the parameters of each query."""

    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.rows = rows
        self.asked: dict[str, dict[str, Any]] = {}
        self.queries: list[str] = []

    def execute_query(self, query: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        self.asked[query] = params or {}
        self.queries.append(query)
        if query == KNOWN_WORDS_SQL:
            return [{"word": word, "known": word in WORDS, "starts_a_word": False} for word in (params or {})["words"]]
        if query == SIMILAR_WORDS_SQL:
            return [{"word": word, "records": records} for word, records in WORDS.items()]
        return self.rows


def _service(rows: list[dict[str, Any]]) -> tuple[SearchService, _Database]:
    service, database = SearchService(), _Database(rows)
    service.db = database  # type: ignore[assignment]
    return service, database


HIT = {
    "total_matches": 12,
    "source_table": "Court Decisions",
    "id": 7,
    "complete_record": {"cold_id": "CD-CHE-7", "case_title": "Mandatory rules"},
    "rank": 3.5,
    "result_date": "2020-01-01",
}


class TestRankedSearch:
    def test_returns_the_page_with_the_total_and_the_correction(self):
        service, database = _service([HIT])
        response = service.full_text_search("mandatry rules", page=2, page_size=5)
        assert response["results"][0]["id"] == "CD-CHE-7"
        assert (response["total_matches"], response["corrected_query"]) == (12, "mandatory rules")
        asked = database.asked[RANKED_SEARCH_SQL]
        assert (asked["skip"], asked["page_size"], asked["tables"]) == (5, 5, None)
        assert [term["literal"] for term in json.loads(asked["terms"])] == ["mandatory", "rules"]

    def test_misspelled_words_of_one_length_share_a_lookup(self):
        service, database = _service([HIT])
        service.full_text_search("rulez partz")
        assert database.queries.count(SIMILAR_WORDS_SQL) == 1

    def test_a_page_past_the_end_keeps_the_total(self):
        service, _ = _service([dict.fromkeys(HIT) | {"total_matches": 12}])
        response = service.full_text_search("mandatory rules", page=99)
        assert (response["results"], response["total_matches"]) == ([], 12)

    @pytest.mark.parametrize("term", ["what is the", "()"])
    def test_a_query_without_words_asks_the_database_nothing(self, term: str):
        service, database = _service([HIT])
        assert service.full_text_search(term)["results"] == []
        assert database.asked == {}

    @pytest.mark.parametrize("term", [None, "", "  "])
    def test_browsing_without_a_term_lists_the_records(self, term: str | None):
        service, database = _service([HIT])
        assert service.full_text_search(term)["results"][0]["id"] == "CD-CHE-7"
        assert RANKED_SEARCH_SQL not in database.asked
