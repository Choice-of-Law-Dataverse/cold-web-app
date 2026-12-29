"""Reads what a visitor typed into the terms that `RANKED_SEARCH_SQL` looks up in `data_views.search_documents`.

PostgreSQL stores and ranks the records; this module adds what it lacks: synonyms, names of jurisdictions,
pinpoints such as "article 3", completion of unfinished words and correction of misspelled ones.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from typing import Any, Protocol

from rapidfuzz import process
from rapidfuzz.distance import OSA

from app.services.search_terms import EQUIVALENT_TERMS, JURISDICTION_ALIASES, ONE_WAY_TERMS, STOP_WORDS, VERSUS_WORDS

Tokens = tuple[str, ...]

_ARTICLE = ("article", "art", "arts", "articles")
_SECTION = ("section", "sec")
PINPOINT_WORDS: dict[str, tuple[str, ...]] = {
    **dict.fromkeys(_ARTICLE, _ARTICLE),
    **dict.fromkeys((*_SECTION, "s"), _SECTION),
}
"""Words that, before a number, point to a place inside an instrument, with the words to look up for each. "s" is not
looked up, because PostgreSQL ignores it and would find every record with the number."""

MIN_CORRECTED_LENGTH = 4
MIN_PREFIX_LENGTH = 4
LONG_WORD_LENGTH = 8
MAX_QUERY_WORDS = 32
MAX_WORD_LENGTH = 64
"""Longer words are cut, because PostgreSQL refuses a query with a word of 2 kB. No record has one this long."""
MAX_TYPOS = 2

_WORD = re.compile(r"[^\W_]+")
_CHUNK = re.compile(r'"([^"]*)"|(\S+)')

KNOWN_WORDS_SQL = """
SELECT
    word,
    numnode(plainto_tsquery('english', word)) = 0
        OR EXISTS (
            SELECT 1 FROM data_views.search_documents WHERE document @@ plainto_tsquery('english', word)
        ) AS known,
    length(word) >= 4 AND EXISTS (
        SELECT 1 FROM data_views.search_documents WHERE document @@ to_tsquery('english', word || ':*')
    ) AS starts_a_word
FROM unnest(CAST(:words AS text[])) AS word
"""

SIMILAR_WORDS_SQL = """
SELECT word, records FROM data_views.search_words WHERE length(word) BETWEEN :shortest AND :longest
"""

RANKED_SEARCH_SQL = """
WITH terms AS MATERIALIZED (
    SELECT
        parsed.*,
        CASE WHEN parsed.has_synonyms THEN (numnode(parsed.query) + 1) / 2.0 ELSE 1 END AS alternatives
    FROM (
        SELECT
            entry.position,
            (entry.term ->> 'required')::boolean AS required,
            (entry.term ->> 'pinpoint')::boolean AS pinpoint,
            jsonb_array_length(entry.term -> 'alternatives') > 1 AS has_synonyms,
            CASE
                WHEN (entry.term ->> 'prefix')::boolean
                    THEN to_tsquery('english', (entry.term ->> 'literal') || ':*')
                ELSE (
                    SELECT CAST(string_agg('(' || CAST(phrase AS text) || ')', ' | ') AS tsquery)
                    FROM (
                        SELECT phraseto_tsquery('english', alternative) AS phrase
                        FROM jsonb_array_elements_text(entry.term -> 'alternatives') AS alternative
                    ) AS phrases
                    WHERE numnode(phrase) > 0
                )
            END AS query,
            CASE
                WHEN (entry.term ->> 'prefix')::boolean
                    THEN to_tsquery('english', (entry.term ->> 'literal') || ':*')
                ELSE phraseto_tsquery('english', entry.term ->> 'literal')
            END AS literal,
            phraseto_tsquery('english', entry.term ->> 'jurisdiction') AS jurisdiction
        FROM jsonb_array_elements(CAST(:terms AS jsonb)) WITH ORDINALITY AS entry(term, position)
    ) AS parsed
    WHERE parsed.query IS NOT NULL AND numnode(parsed.query) > 0
),
matches AS MATERIALIZED (
    SELECT
        d.table_name,
        d.record_id,
        d.unanswered,
        t.position,
        t.required,
        t.pinpoint,
        t.alternatives * (
            ts_rank('{0.1, 0.3, 0.6, 1.0}', d.document, t.query, 1) + ts_rank(d.topics, t.query, 1)
        ) AS relevance,
        ts_filter(d.document, '{a}') @@ t.query AS in_name,
        ts_filter(d.document, '{a,b}') @@ t.query AS in_name_or_jurisdiction,
        ts_filter(d.document, '{a}') @@ t.literal AS literally_in_name,
        ts_filter(d.document, '{a,b}') @@ t.literal AS literally_in_name_or_jurisdiction
    FROM terms t
    JOIN data_views.search_documents d ON d.document @@ t.query
    WHERE t.jurisdiction IS NULL
       OR ts_filter(d.document, '{b}') @@ t.jurisdiction
       OR ts_filter(d.document, '{a,c,d}') @@ t.query
),
rarity AS MATERIALIZED (
    SELECT
        t.position,
        greatest(ln((answered.records + 1.0) / (count(m.record_id) FILTER (WHERE NOT m.unanswered) + 1.0)), 0.05) AS weight
    FROM terms t
    CROSS JOIN (SELECT count(*) AS records FROM data_views.search_documents WHERE NOT unanswered) AS answered
    LEFT JOIN matches m ON m.position = t.position
    GROUP BY t.position, answered.records
),
wanted AS MATERIALIZED (
    SELECT
        count(*) AS terms,
        count(*) FILTER (WHERE t.required) AS required,
        count(*) FILTER (WHERE NOT t.pinpoint) AS naming,
        sum(r.weight) AS weight
    FROM terms t
    JOIN rarity r USING (position)
),
covered AS (
    SELECT
        m.table_name,
        m.record_id,
        sum(m.relevance * r.weight) AS relevance,
        sum(r.weight) / max(w.weight) AS coverage,
        count(*) = max(w.terms) AS complete,
        count(*) FILTER (WHERE m.required) = max(w.required) AS has_required,
        max(w.naming) > 0
            AND count(*) FILTER (WHERE NOT m.pinpoint AND m.in_name_or_jurisdiction) = max(w.naming)
            AND bool_or(NOT m.pinpoint AND m.in_name) AS named,
        max(w.naming) > 0
            AND count(*) FILTER (WHERE NOT m.pinpoint AND m.literally_in_name_or_jurisdiction) = max(w.naming)
            AND bool_or(NOT m.pinpoint AND m.literally_in_name) AS literally_named
    FROM matches m
    JOIN rarity r USING (position)
    CROSS JOIN wanted w
    GROUP BY m.table_name, m.record_id
),
filtered AS MATERIALIZED (
    SELECT
        c.*,
        d.unanswered,
        d.question,
        d.result_date,
        d.usefulness,
        CAST(strip(to_tsvector('english', :name)) AS text) = ANY(d.names) AS exact,
        count(*) FILTER (WHERE c.complete AND NOT d.unanswered) OVER () AS complete_answered
    FROM covered c
    JOIN data_views.search_documents d USING (table_name, record_id)
    WHERE (CAST(:tables AS text[]) IS NULL OR d.table_name = ANY(CAST(:tables AS text[])))
      AND (
        CAST(:jurisdictions AS text[]) IS NULL OR d.jurisdictions IS NULL
        OR EXISTS (SELECT 1 FROM unnest(CAST(:jurisdictions AS text[])) AS name WHERE d.jurisdictions ILIKE '%' || name || '%')
      )
      AND (
        CAST(:themes AS text[]) IS NULL OR d.themes IS NULL
        OR EXISTS (SELECT 1 FROM unnest(CAST(:themes AS text[])) AS name WHERE d.themes ILIKE '%' || name || '%')
      )
),
scored AS (
    SELECT
        f.*,
        CASE
            WHEN f.complete AND f.literally_named THEN 10 * f.relevance + 20
            WHEN f.complete AND f.named THEN (10 * f.relevance + 10) * f.usefulness
            ELSE 10 * f.relevance * f.coverage ^ 2 * f.usefulness
        END AS score
    FROM filtered f
    WHERE f.complete
       OR (NOT f.unanswered AND f.complete_answered < 10 AND f.coverage >= 0.5 AND f.has_required)
),
ranked AS MATERIALIZED (
    SELECT
        s.*,
        CASE
            WHEN s.question IS NULL THEN s.score
            ELSE s.score * greatest(0.3, 0.9 ^ (row_number() OVER (
                PARTITION BY s.unanswered, s.question ORDER BY s.score DESC, s.table_name, s.record_id
            ) - 1))
        END AS rank
    FROM scored s
),
chosen AS (
    SELECT
        r.*,
        row_number() OVER (
            ORDER BY
                r.unanswered,
                CASE WHEN :sort_by_date THEN r.complete END DESC,
                CASE WHEN :sort_by_date THEN r.result_date END DESC NULLS LAST,
                r.exact DESC,
                r.rank DESC,
                r.table_name,
                r.record_id
        ) AS place
    FROM ranked r
)
SELECT
    total.matches AS total_matches,
    d.table_name AS source_table,
    d.record_id AS id,
    d.complete_record,
    CAST(c.rank AS real) AS rank,
    d.result_date
FROM (SELECT count(*) AS matches FROM ranked) AS total
LEFT JOIN chosen c ON c.place > :skip AND c.place <= :skip + :page_size
LEFT JOIN data_views.search_documents d ON d.table_name = c.table_name AND d.record_id = c.record_id
ORDER BY c.place
"""


def tokenize(text: str) -> Tokens:
    """Split text into lowercase, unaccented words, as `data_views.search_normalize` does."""
    if not text.isascii():
        text = "".join(char for char in unicodedata.normalize("NFD", text) if not unicodedata.combining(char))
    return tuple(_WORD.findall(text.lower()))


class Vocabulary(Protocol):
    """The words that the searchable records contain."""

    def known(self, words: Sequence[str]) -> Mapping[str, tuple[bool, bool]]:
        """For each word, whether a record contains it and whether a record has a word that starts with it."""
        ...

    def of_length(self, shortest: int, longest: int) -> Mapping[str, int]:
        """The words of the given lengths, with the number of records that contain each."""
        ...


@dataclass(frozen=True)
class Term:
    """One idea in the query, matched by any of its alternatives."""

    literal: str
    """The words as typed, for telling a record that uses them from one that only uses a synonym."""
    alternatives: Tokens
    prefix: bool = False
    jurisdiction: str | None = None
    """The jurisdiction the term names. It is matched in full, so that "Guinea" is not found by "Equatorial"."""
    required: bool = False
    """Whether every result must match it, as it must a jurisdiction or a quoted phrase."""
    pinpoint: bool = False
    """Whether it points inside a record, as "article 3" does, and so is no part of a record's name."""


@dataclass(frozen=True)
class ParsedQuery:
    terms: list[Term]
    name: str
    """The searched words, for recognizing a query that is exactly the name of a record."""
    corrected_query: str | None

    def parameters(self) -> list[dict[str, Any]]:
        return [asdict(term) for term in self.terms]


@dataclass(frozen=True)
class _Word:
    tokens: Tokens
    quoted: bool = False
    prefix: bool = False


def _joined(tokens: Iterable[str]) -> str:
    return " ".join(tokens)


def _build_synonyms() -> dict[Tokens, Term]:
    """The term each known expression stands for.

    Names of jurisdictions that are common words ("US") or initials ("U.S.") are recognized but not looked up in the
    text, where they would find unrelated records.
    """
    synonyms: dict[Tokens, Term] = {}
    for group in EQUIVALENT_TERMS:
        phrases = [tokenize(term) for term in group]
        term = Term("", tuple(dict.fromkeys(_joined(phrase) for phrase in phrases)))
        synonyms.update(dict.fromkeys(phrases, term))
    for typed, group in ONE_WAY_TERMS.items():
        synonyms[tokenize(typed)] = Term("", tuple(_joined(tokenize(term)) for term in group))
    for name, aliases in JURISDICTION_ALIASES.items():
        canonical = tokenize(name)
        phrases = [canonical, *(tokenize(alias) for alias in aliases)]
        elsewhere = tuple(
            _joined(phrase) for phrase in phrases if not STOP_WORDS.issuperset(phrase) and any(len(word) > 1 for word in phrase)
        )
        term = Term("", elsewhere, jurisdiction=_joined(canonical), required=True)
        synonyms.update(dict.fromkeys(phrases, term))
    return synonyms


_SYNONYMS = _build_synonyms()
_LONGEST_SYNONYM = max(len(tokens) for tokens in _SYNONYMS)
_SYNONYM_WORDS = frozenset(word for tokens in _SYNONYMS for word in tokens)


def _correct(word: str, vocabulary: Vocabulary) -> str | None:
    """The indexed word a misspelled one most likely stands for."""
    if len(word) < MIN_CORRECTED_LENGTH or any(char.isdigit() for char in word):
        return None
    allowed = MAX_TYPOS if len(word) >= LONG_WORD_LENGTH else 1
    words = vocabulary.of_length(max(MIN_CORRECTED_LENGTH, len(word) - allowed), len(word) + allowed)
    candidates = process.extract(word, list(words), scorer=OSA.distance, score_cutoff=allowed, limit=None)
    if not candidates:
        return None
    return min(candidates, key=lambda candidate: (candidate[1], -words[candidate[0]], candidate[0]))[0]


def _read_words(query: str, vocabulary: Vocabulary) -> tuple[list[_Word], str | None]:
    """Split the query into words, completing or correcting those no record contains."""
    typed: list[tuple[_Word, tuple[int, int]]] = []
    remaining = MAX_QUERY_WORDS
    for match in _CHUNK.finditer(query):
        quoted = match.group(1) is not None
        text = match.group(1) if quoted else match.group(2)
        tokens = tuple(token[:MAX_WORD_LENGTH] for token in tokenize(text) if token not in VERSUS_WORDS)[:remaining]
        if tokens:
            remaining -= len(tokens)
            typed.append((_Word(tokens, quoted), match.span()))

    unsure = [
        word.tokens[0]
        for word, _ in typed
        if not word.quoted and len(word.tokens) == 1 and word.tokens[0] not in _SYNONYM_WORDS | STOP_WORDS
    ]
    known = vocabulary.known(list(dict.fromkeys(unsure))) if unsure else {}

    words: list[_Word] = []
    corrections: list[tuple[int, int, str]] = []
    for word, (start, end) in typed:
        token = word.tokens[0]
        is_known, starts_a_word = (
            known.get(token, (True, False)) if len(word.tokens) == 1 and not word.quoted else (True, False)
        )
        if is_known:
            words.append(word)
        elif starts_a_word and len(token) >= MIN_PREFIX_LENGTH:
            words.append(replace(word, prefix=True))
        elif correction := _correct(token, vocabulary):
            words.append(_Word((correction,)))
            corrections.append((start, end, correction))
        else:
            words.append(word)
    corrected = query
    for start, end, correction in reversed(corrections):
        corrected = corrected[:start] + correction + corrected[end:]
    return words, corrected if corrected != query else None


def _read_pinpoint(words: list[_Word]) -> Term | None:
    """Read "article 3" or "Art. 116" as one idea instead of a common word and a stray number."""
    tokens = tuple(token for word in words[:2] for token in word.tokens)
    if len(words) < 2 or len(tokens) != 2 or tokens[0] not in PINPOINT_WORDS or not tokens[1][0].isdigit():
        return None
    return Term(_joined(tokens), tuple(f"{word} {tokens[1]}" for word in PINPOINT_WORDS[tokens[0]]), pinpoint=True)


def _read_synonym(words: list[_Word]) -> tuple[Term, int] | None:
    """The longest known expression at the start of `words`, and how many words it takes."""
    for length in range(min(_LONGEST_SYNONYM, len(words)), 0, -1):
        span = words[:length]
        if any(word.quoted or word.prefix for word in span):
            continue
        tokens = tuple(token for word in span for token in word.tokens)
        if synonym := _SYNONYMS.get(tokens):
            return replace(synonym, literal=_joined(tokens)), length
    return None


def _read_terms(words: list[_Word]) -> list[Term]:
    """Turn words into the ideas they express, replacing known expressions by their synonyms."""
    terms: list[Term] = []
    position = 0
    while position < len(words):
        word = words[position]
        if pinpoint := _read_pinpoint(words[position:]):
            terms.append(pinpoint)
            position += 2
        elif found := _read_synonym(words[position:]):
            terms.append(found[0])
            position += found[1]
        else:
            position += 1
            if word.quoted or len(word.tokens) != 1 or word.tokens[0] not in STOP_WORDS:
                phrase = _joined(word.tokens)
                terms.append(Term(phrase, (phrase,), prefix=word.prefix, required=word.quoted))
    unique: dict[Tokens, Term] = {}
    for term in terms:
        if term.required or term.alternatives not in unique:
            unique[term.alternatives] = term
    return list(unique.values())


def parse_query(query: str, vocabulary: Vocabulary) -> ParsedQuery:
    words, corrected_query = _read_words(query, vocabulary)
    name = _joined(token for word in words for token in word.tokens)
    return ParsedQuery(_read_terms(words), name, corrected_query)
