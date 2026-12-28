"""In-memory BM25 search over every searchable CoLD record.

The whole searchable corpus is small enough to hold in SQLite's FTS5, which adds what the PostgreSQL function
`data_views.search_all_v2` lacks: scores that weigh rare words and titles above incidental mentions, matching that
ignores accents, synonyms, typo correction, and partial matches when no record contains every word.
"""

from __future__ import annotations

import json
import math
import re
import sqlite3
import threading
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

from rapidfuzz import process
from rapidfuzz.distance import OSA

from app.services.search_terms import EQUIVALENT_TERMS, JURISDICTION_ALIASES, STOP_WORDS

Tokens = tuple[str, ...]

COLUMN_WEIGHTS: dict[str, float] = {
    "identifier": 4.0,
    "title": 8.0,
    "citation": 5.0,
    "question": 4.0,
    "jurisdiction": 5.0,
    "theme": 4.0,
    "summary": 2.5,
    "body": 1.0,
    "kind": 0.5,
}

FIELD_COLUMNS: dict[str, tuple[str, ...]] = {
    "identifier": ("cold_id",),
    "title": (
        "case_title",
        "title",
        "title_in_english",
        "official_title",
        "abbreviation",
        "name",
        "set_of_rules",
        "case_number",
    ),
    "citation": ("case_citation", "author", "editor", "publication_title", "arbitral_institutions"),
    "question": ("question", "adapted_question"),
    "jurisdiction": ("jurisdictions",),
    "theme": ("themes",),
    "summary": (
        "answer",
        "position",
        "more_information",
        "abstract",
        "abstract_note",
        "choice_of_law_issue",
        "court_s_position",
        "relevant_facts",
        "pil_provisions",
        "relevant_provisions",
        "award_summary",
        "context",
        "instance",
        "manual_tags",
        "seat_town",
        "nature_of_the_award",
    ),
    "body": (
        "oup_book_quote",
        "quote",
        "translated_excerpt",
        "text_of_the_relevant_legal_provisions",
        "english_translation",
        "original_text",
        "full_text_of_the_provisions",
        "publisher",
        "date",
        "publication_date_iso",
        "publication_year",
        "year",
        "in_force_from",
        "doi",
        "isbn",
    ),
}

EXACT_NAME_FIELDS = (
    "cold_id",
    "case_title",
    "case_citation",
    "title",
    "title_in_english",
    "official_title",
    "abbreviation",
    "name",
    "set_of_rules",
)
"""Fields that identify a record on their own: a query equal to one of them asks for that record."""

NAME_COLUMNS = "{identifier title citation}"
"""Columns that name a record, as opposed to describing what it says."""

NAME_AND_JURISDICTION_COLUMNS = "{identifier title citation jurisdiction}"

PINPOINT_WORDS: dict[str, tuple[str, ...]] = {
    word: group for group in (("article", "art", "arts", "articles"), ("section", "sec", "s")) for word in group
}
"""Words that, before a number, point to a place inside an instrument."""

KIND_SYNONYMS: dict[str, str] = {
    "Answers": "answer response",
    "HCCH Answers": "answer HCCH",
    "Court Decisions": "court decision case law precedent judgment",
    "Domestic Instruments": "domestic instrument legislation law statute code",
    "Regional Instruments": "regional instrument agreement protocol",
    "International Instruments": "international instrument treaty convention",
    "Literature": "literature publication article book",
    "Arbitral Awards": "arbitral award arbitration",
    "Arbitral Rules": "arbitral rules arbitration procedure",
}

NO_ANSWER = "no data"
UNINFORMATIVE_ANSWERS = frozenset(
    {"not applicable", "jurisdiction does not cover this question", "no information", "nothing found"}
)
UNINFORMATIVE_ANSWER_FACTOR = 0.6
MARGINAL_CASE_RANK = 5
MARGINAL_CASE_FACTOR = 0.6
NAME_MATCH_BONUS = 10.0
LITERAL_NAME_MATCH_BONUS = 20.0
REPEATED_QUESTION_FACTOR = 0.9
REPEATED_QUESTION_FLOOR = 0.3
ENOUGH_MATCHES = 10
PARTIAL_MATCH_SHARE = 0.5
MIN_CORRECTED_LENGTH = 4
MIN_PREFIX_LENGTH = 4
LONG_WORD_LENGTH = 8
MAX_QUERY_WORDS = 32

_WORD = re.compile(r"[^\W_]+")
_CHUNK = re.compile(r'"([^"]*)"|(\S+)')


def tokenize(text: str) -> Tokens:
    """Split text into the lowercase, unaccented words that FTS5's `unicode61` tokenizer produces."""
    if not text.isascii():
        text = "".join(char for char in unicodedata.normalize("NFD", text) if not unicodedata.combining(char))
    return tuple(_WORD.findall(text.lower()))


@dataclass(frozen=True)
class SearchRecord:
    """One searchable record, as `data_views.search_all_v2` returns it."""

    source_table: str
    record_id: int
    complete_record: dict[str, Any]
    result_date: str | None = None
    provisions: str = ""
    """Text of the legal provisions that belong to an instrument."""


PROVISION_TABLES = ("Domestic Legal Provisions", "Regional Legal Provisions", "International Legal Provisions")
_PROVISION_TEXT_FIELD = re.compile(r"article|provision|title|full_text")


def provision_texts(provisions: Iterable[dict[str, Any]]) -> dict[str, str]:
    """The text of all provisions of each instrument, by the instrument's CoLD ID.

    A provision's CoLD ID starts with that of its instrument, as in `DI-CHE-1 Art. 5`.
    """
    texts: dict[str, list[str]] = {}
    for provision in provisions:
        instrument = str(provision["cold_id"]).split(" ")[0]
        texts.setdefault(instrument, []).extend(
            str(value) for field, value in provision.items() if value and _PROVISION_TEXT_FIELD.match(field)
        )
    return {instrument: "\n".join(parts) for instrument, parts in texts.items()}


@dataclass(frozen=True)
class SearchHit:
    source_table: str
    record_id: int
    complete_record: dict[str, Any]
    result_date: str | None
    rank: float


@dataclass(frozen=True)
class SearchPage:
    hits: list[SearchHit]
    total_matches: int
    corrected_query: str | None = None
    """The query that was searched instead, when a word had to be corrected."""


@dataclass(frozen=True)
class _Entry:
    source_table: str
    record_id: int
    payload: str
    result_date: str | None
    jurisdictions: str | None
    themes: str | None
    question: str | None
    names: frozenset[Tokens]
    """The title, citation and CoLD ID, for recognizing a query that is exactly one of them."""
    usefulness: float


@dataclass(frozen=True)
class _Term:
    """One idea in the query, matched by any of its alternatives."""

    expression: str
    required: bool = False
    literal: str = ""
    """The words as typed, for telling a record that uses them from one that only uses a synonym."""
    pinpoint: bool = False
    """Whether it points inside a record, as "article 3" does, and so is no part of a record's name."""


@dataclass(frozen=True)
class _Word:
    tokens: Tokens
    quoted: bool = False
    prefix: bool = False


@dataclass
class _Vocabulary:
    words: Counter[str] = field(default_factory=Counter[str])
    seen: set[str] = field(default_factory=set[str])

    def add(self, text: str) -> None:
        if text and text not in self.seen:
            self.seen.add(text)
            self.words.update(word for word in tokenize(text) if not word.isdigit())


def _phrase(tokens: Tokens) -> str:
    return '"' + " ".join(tokens) + '"'


def _read_pinpoint(words: list[_Word]) -> _Term | None:
    """Read "article 3" or "Art. 116" as one idea instead of a common word and a stray number."""
    tokens = tuple(token for word in words[:2] for token in word.tokens)
    if len(words) < 2 or len(tokens) != 2 or tokens[0] not in PINPOINT_WORDS or not tokens[1][0].isdigit():
        return None
    forms = " OR ".join(_phrase((word, tokens[1])) for word in PINPOINT_WORDS[tokens[0]])
    return _Term(f"({forms})", literal=_phrase(tokens), pinpoint=True)


def _named_by(terms: list[str]) -> str:
    """Match records whose name holds every term, where the jurisdiction may supply some but not all of them."""
    return f"({NAME_AND_JURISDICTION_COLUMNS} : ({' AND '.join(terms)})) AND ({NAME_COLUMNS} : ({' OR '.join(terms)}))"


def _build_synonyms() -> dict[Tokens, _Term]:
    synonyms: dict[Tokens, _Term] = {}
    for group in EQUIVALENT_TERMS:
        phrases = [tokenize(term) for term in group]
        term = _Term("(" + " OR ".join(dict.fromkeys(_phrase(phrase) for phrase in phrases)) + ")")
        synonyms.update(dict.fromkeys(phrases, term))
    for name, aliases in JURISDICTION_ALIASES.items():
        canonical = tokenize(name)
        jurisdiction = f"jurisdiction : {_phrase(canonical)}"
        phrases = [canonical, *(tokenize(alias) for alias in aliases)]
        elsewhere = " OR ".join(_phrase(phrase) for phrase in phrases if not STOP_WORDS.issuperset(phrase))
        term = _Term(f"({jurisdiction} OR - jurisdiction : ({elsewhere}))", required=True)
        synonyms.update(dict.fromkeys(phrases, term))
    return synonyms


_SYNONYMS = _build_synonyms()
_LONGEST_SYNONYM = max(len(tokens) for tokens in _SYNONYMS)
_SYNONYM_WORDS = frozenset(word for tokens in _SYNONYMS for word in tokens)


def _joined(record: dict[str, Any], fields: Iterable[str]) -> str:
    return "\n".join(str(record[name]) for name in fields if record.get(name))


def _is_marginal(record: dict[str, Any]) -> bool:
    try:
        return float(record["case_rank"]) <= MARGINAL_CASE_RANK
    except KeyError, TypeError, ValueError:
        return False


def _is_unanswered(record: SearchRecord) -> bool:
    return record.source_table == "Answers" and NO_ANSWER in str(record.complete_record.get("answer") or "").lower()


def _usefulness(source_table: str, record: dict[str, Any]) -> float:
    """How much of its score a record keeps, given what curators say about it."""
    if source_table == "Court Decisions" and _is_marginal(record):
        return MARGINAL_CASE_FACTOR
    if source_table == "Answers" and str(record.get("answer") or "").strip().lower() in UNINFORMATIVE_ANSWERS:
        return UNINFORMATIVE_ANSWER_FACTOR
    return 1.0


def _name_key(name: str) -> Tokens:
    return tuple(word for word in tokenize(name) if word not in STOP_WORDS)


def _contains_any(value: str | None, wanted: list[str]) -> bool:
    """Whether a filter keeps a record; records of a kind without the filtered field are always kept."""
    return value is None or any(item in value for item in wanted)


class _RecordTable:
    """A full-text table of records, numbered from 1 in the order of `entries`."""

    def __init__(self, records: Iterable[SearchRecord], vocabulary: _Vocabulary) -> None:
        self._lock = threading.Lock()
        self.entries: list[_Entry] = []
        self._db = sqlite3.connect(":memory:", check_same_thread=False)
        self._db.execute(
            f"CREATE VIRTUAL TABLE records USING fts5({', '.join(COLUMN_WEIGHTS)}, "
            "content='', tokenize='porter unicode61 remove_diacritics 2')"
        )
        placeholders = ", ".join("?" * (len(COLUMN_WEIGHTS) + 1))
        self._db.executemany(
            f"INSERT INTO records (rowid, {', '.join(COLUMN_WEIGHTS)}) VALUES ({placeholders})",  # noqa: S608
            (self._add(record, vocabulary) for record in records),
        )
        self._db.execute("INSERT INTO records (records) VALUES ('optimize')")
        self._db.commit()

    def _add(self, record: SearchRecord, vocabulary: _Vocabulary) -> tuple[Any, ...]:
        complete = record.complete_record
        columns = {name: _joined(complete, fields) for name, fields in FIELD_COLUMNS.items()}
        columns["body"] += "\n" + record.provisions
        columns["kind"] = KIND_SYNONYMS.get(record.source_table, "")
        for name in ("title", "citation", "question", "jurisdiction", "theme", "summary"):
            vocabulary.add(columns[name])
        jurisdictions, themes = complete.get("jurisdictions"), complete.get("themes")
        self.entries.append(
            _Entry(
                source_table=record.source_table,
                record_id=record.record_id,
                payload=json.dumps(complete, default=str),
                result_date=record.result_date,
                jurisdictions=jurisdictions.lower() if isinstance(jurisdictions, str) else None,
                themes=themes.lower() if isinstance(themes, str) else None,
                question=complete.get("question"),
                names=frozenset(_name_key(str(complete[name])) for name in EXACT_NAME_FIELDS if complete.get(name)) - {()},
                usefulness=_usefulness(record.source_table, complete),
            )
        )
        return (len(self.entries), *(columns[name] for name in COLUMN_WEIGHTS))

    def scores(self, expression: str) -> dict[int, float]:
        weights = ", ".join(str(weight) for weight in COLUMN_WEIGHTS.values())
        with self._lock:
            rows = self._db.execute(
                f"SELECT rowid, -bm25(records, {weights}) FROM records WHERE records MATCH ?",  # noqa: S608
                (expression,),
            ).fetchall()
        return dict(rows)

    def matching(self, expression: str) -> set[int]:
        with self._lock:
            return {row[0] for row in self._db.execute("SELECT rowid FROM records WHERE records MATCH ?", (expression,))}

    def contains(self, expression: str) -> bool:
        with self._lock:
            return self._db.execute("SELECT 1 FROM records WHERE records MATCH ? LIMIT 1", (expression,)).fetchone() is not None


class SearchIndex:
    """An immutable snapshot of the searchable records. Safe to query from several threads.

    Answers of "No data" outnumber all other records. They have a table of their own, listed after everything else, so
    that their repeated questions do not make the words of a theme look too common to matter.
    """

    def __init__(self, records: Iterable[SearchRecord]) -> None:
        answered: list[SearchRecord] = []
        unanswered: list[SearchRecord] = []
        for record in records:
            (unanswered if _is_unanswered(record) else answered).append(record)
        vocabulary = _Vocabulary()
        self._answered = _RecordTable(answered, vocabulary)
        self._unanswered = _RecordTable(unanswered, vocabulary)
        self._words = vocabulary.words
        self._word_list = [word for word in vocabulary.words if len(word) >= MIN_CORRECTED_LENGTH]

    def __len__(self) -> int:
        return len(self._answered.entries) + len(self._unanswered.entries)

    def _is_known(self, expression: str) -> bool:
        return self._answered.contains(expression) or self._unanswered.contains(expression)

    def _correct(self, word: str) -> str | None:
        """The indexed word a misspelled one most likely stands for."""
        if len(word) < MIN_CORRECTED_LENGTH or any(char.isdigit() for char in word):
            return None
        allowed = 2 if len(word) >= LONG_WORD_LENGTH else 1
        candidates = process.extract(word, self._word_list, scorer=OSA.distance, score_cutoff=allowed, limit=None)
        if not candidates:
            return None
        return min(candidates, key=lambda candidate: (candidate[1], -self._words[candidate[0]]))[0]

    def _read_words(self, query: str) -> tuple[list[_Word], str | None]:
        """Split the query into words, completing or correcting those no record contains."""
        words: list[_Word] = []
        remaining = MAX_QUERY_WORDS
        corrected = query
        for match in _CHUNK.finditer(query):
            if not remaining:
                break
            quoted = match.group(1) is not None
            tokens = tokenize(match.group(1) if quoted else match.group(2))[:remaining]
            if not tokens:
                continue
            remaining -= len(tokens)
            word = _Word(tokens, quoted)
            token = tokens[0]
            if not quoted and len(tokens) == 1 and token not in _SYNONYM_WORDS and not self._is_known(_phrase(tokens)):
                if len(token) >= MIN_PREFIX_LENGTH and self._is_known(f"{_phrase(tokens)} *"):
                    word = _Word(tokens, prefix=True)
                elif correction := self._correct(token):
                    word = _Word((correction,))
                    corrected = re.sub(rf"(?<!\w){re.escape(match.group(2))}(?!\w)", correction, corrected, count=1)
            words.append(word)
        return words, corrected if corrected != query else None

    @staticmethod
    def _read_terms(words: list[_Word]) -> list[_Term]:
        """Turn words into the ideas they express, replacing known expressions by their synonyms."""
        terms: list[_Term] = []
        position = 0
        while position < len(words):
            if pinpoint := _read_pinpoint(words[position:]):
                terms.append(pinpoint)
                position += 2
                continue
            for length in range(min(_LONGEST_SYNONYM, len(words) - position), 0, -1):
                span = words[position : position + length]
                if any(word.quoted or word.prefix for word in span):
                    continue
                synonym = _SYNONYMS.get(tuple(token for word in span for token in word.tokens))
                if synonym:
                    typed = _phrase(tuple(token for word in span for token in word.tokens))
                    terms.append(replace(synonym, literal=typed))
                    position += length
                    break
            else:
                word = words[position]
                position += 1
                if word.quoted or len(word.tokens) != 1 or word.tokens[0] not in STOP_WORDS:
                    typed = _phrase(word.tokens) + (" *" if word.prefix else "")
                    terms.append(_Term(typed, literal=typed))
        if not terms:
            terms = [_Term(_phrase(word.tokens), literal=_phrase(word.tokens)) for word in words]
        return list({term.expression: term for term in terms}.values())

    def _partial_matches(self, terms: list[_Term]) -> dict[int, float]:
        """Records with the words that carry most of the query's meaning, and always the jurisdiction it names.

        A word counts for more the fewer records contain it: "floating choice of law" is about "floating".
        """
        found = [self._answered.matching(term.expression) for term in terms]
        rarity = [math.log((len(self._answered.entries) + 1) / (len(rows) + 1)) for rows in found]
        total = sum(rarity)
        covered: dict[int, float] = {}
        for rows, weight in zip(found, rarity, strict=True):
            for row in rows:
                covered[row] = covered.get(row, 0.0) + weight
        required = [rows for term, rows in zip(terms, found, strict=True) if term.required]
        scores = self._answered.scores(" OR ".join(term.expression for term in terms))
        return {
            row: score * (covered[row] / total) ** 2
            for row, score in scores.items()
            if total > 0 and covered[row] / total >= PARTIAL_MATCH_SHARE and all(row in rows for rows in required)
        }

    @staticmethod
    def _rank(table: _RecordTable, scores: dict[int, float], query: str, terms: list[_Term]) -> list[tuple[_Entry, float]]:
        """Order matches by relevance: the record the query names, then records named by its words, then the rest."""
        entries = table.entries
        naming = [term for term in terms if not term.pinpoint] or terms
        named = table.matching(_named_by([term.expression for term in naming]))
        named_literally = table.matching(_named_by([term.literal for term in naming]))
        weighted: dict[int, float] = {}
        for row, score in scores.items():
            if row in named_literally:
                weighted[row] = score + LITERAL_NAME_MATCH_BONUS
            else:
                weighted[row] = (score + NAME_MATCH_BONUS * (row in named)) * entries[row - 1].usefulness

        repeats: Counter[str] = Counter()
        for row in sorted(weighted, key=lambda row: (-weighted[row], row)):
            if question := entries[row - 1].question:
                weighted[row] *= max(REPEATED_QUESTION_FLOOR, REPEATED_QUESTION_FACTOR ** repeats[question])
                repeats[question] += 1

        name = _name_key(query)
        order = sorted(weighted, key=lambda row: (name not in entries[row - 1].names, -weighted[row], row))
        return [(entries[row - 1], weighted[row]) for row in order]

    def search(
        self,
        query: str,
        tables: Sequence[str] | None = None,
        jurisdictions: Sequence[str] | None = None,
        themes: Sequence[str] | None = None,
        page: int = 1,
        page_size: int = 50,
        sort_by_date: bool = False,
    ) -> SearchPage:
        words, corrected_query = self._read_words(query)
        if not words:
            return SearchPage([], 0)
        terms = self._read_terms(words)
        everything = " AND ".join(term.expression for term in terms)
        whole_phrase = _phrase(tuple(token for word in words for token in word.tokens))
        wanted = f"({everything}) OR {whole_phrase}"
        keep = self._filter(tables, jurisdictions, themes)

        def kept(table: _RecordTable, scores: dict[int, float]) -> dict[int, float]:
            return {row: score for row, score in scores.items() if keep(table.entries[row - 1])}

        ranked: list[tuple[_Entry, float]] = []
        for table in (self._answered, self._unanswered):
            scores = kept(table, table.scores(wanted))
            if table is self._answered and len(terms) > 1 and len(scores) < ENOUGH_MATCHES:
                scores = kept(table, self._partial_matches(terms)) | scores
            matches = self._rank(table, scores, corrected_query or query, terms)
            if sort_by_date:
                matches.sort(key=lambda match: match[0].result_date or "", reverse=True)
            ranked += matches

        start = (page - 1) * page_size
        return SearchPage(
            hits=[
                SearchHit(entry.source_table, entry.record_id, json.loads(entry.payload), entry.result_date, score)
                for entry, score in ranked[start : start + page_size]
            ],
            total_matches=len(ranked),
            corrected_query=corrected_query,
        )

    @staticmethod
    def _filter(
        tables: Sequence[str] | None, jurisdictions: Sequence[str] | None, themes: Sequence[str] | None
    ) -> Callable[[_Entry], bool]:
        wanted_tables = set(tables or ())
        wanted_jurisdictions = [name.lower() for name in jurisdictions or ()]
        wanted_themes = [name.lower() for name in themes or ()]

        def keep(entry: _Entry) -> bool:
            return (
                (not wanted_tables or entry.source_table in wanted_tables)
                and (not wanted_jurisdictions or _contains_any(entry.jurisdictions, wanted_jurisdictions))
                and (not wanted_themes or _contains_any(entry.themes, wanted_themes))
            )

        return keep
