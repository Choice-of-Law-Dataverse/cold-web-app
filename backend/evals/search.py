"""Compare CoLD's search ranking in this checkout with the search that is live.

Builds the index from every published record, then asks the same questions of it and of the public API:

- known items: a record's title, misspelled title, citation, or party and jurisdiction should find that record;
- topics: a researcher's question should return records whose curated fields match what it asks for.

Cases are split by a hash into `dev`, for tuning weights and synonyms, and a held-out `test` set, for deciding.

    uv run python -m evals.search --split test
    uv run python -m evals.search --split dev --show-misses

Records and live answers are cached in `analyzer-eval/search/`; pass `--refresh` to fetch them again.
"""

import argparse
import hashlib
import json
import re
import time
import unicodedata
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from statistics import mean
from typing import Any

import httpx2

from app.services.search_index import PROVISION_TABLES, SearchIndex, SearchRecord, provision_texts, tokenize
from app.services.search_terms import STOP_WORDS

API = "https://api.cold.global/api/v1"
CACHE_DIR = Path("analyzer-eval/search")
TABLES = (
    "Answers",
    "HCCH Answers",
    "Court Decisions",
    "Domestic Instruments",
    "Regional Instruments",
    "International Instruments",
    "Literature",
    "Arbitral Awards",
    "Arbitral Rules",
)
TOP = 10
LONG_TITLE_WORDS = 2
OPEN_KINDS = ("theme alone", "topic")
"""Kinds of case with many relevant records, for which their share of the first results matters."""

Record = dict[str, Any]


@dataclass(frozen=True)
class Case:
    kind: str
    query: str
    relevant: Callable[[Record], bool]


@dataclass(frozen=True)
class Score:
    reciprocal_rank: float
    precision: float
    found: bool
    empty: bool


def _snake(name: str) -> str:
    return re.sub(r"(?<=[a-z0-9])([A-Z])|(?<=[A-Z])([A-Z])(?=[a-z])", r"_\1\2", name).lower().replace("alpha3_", "alpha_3_")


def _get(client: httpx2.Client, path: str, params: dict[str, Any]) -> Any:
    response = client.get(f"{API}{path}", params=params, timeout=120)
    response.raise_for_status()
    return response.json()


def _fetch_records(client: httpx2.Client) -> dict[str, list[Record]]:
    """Every published record, with the jurisdictions and themes that search attaches to it."""
    corpus: dict[str, list[Record]] = {}
    for table in (*TABLES, *PROVISION_TABLES, "Jurisdictions"):
        corpus[table] = _get(client, "/search/full_table", {"table": table})
    for table in TABLES[1:]:
        by_id = {record["id"]: record for record in corpus[table]}
        page, total = 1, 1
        while (page - 1) * 100 < total:
            found = _get(client, "/search/", {"tables": table, "page": page, "page_size": 100})
            total, page = found["totalMatches"], page + 1
            for record in found["results"]:
                by_id[record["id"]] = by_id.get(record["id"], {}) | record
        corpus[table] = list(by_id.values())
    return corpus


def _cached(name: str, refresh: bool, build: Callable[[], Any]) -> Any:
    path = CACHE_DIR / f"{name}.json"
    if refresh or not path.exists():
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(build()))
    return json.loads(path.read_text())


def build_index(corpus: dict[str, list[Record]]) -> SearchIndex:
    excluded = {j["alpha3Code"] for j in corpus["Jurisdictions"] if j.get("irrelevant") not in (None, False, "False")}
    provisions = provision_texts(
        {_snake(key): value for key, value in record.items()} for table in PROVISION_TABLES for record in corpus[table]
    )
    return SearchIndex(
        SearchRecord(
            source_table=table,
            record_id=number,
            complete_record={_snake(key): value for key, value in record.items() if value is not None},
            result_date=record.get("resultDate"),
            provisions=provisions.get(str(record.get("coldId")), ""),
        )
        for table in TABLES
        for number, record in enumerate(corpus[table], start=1)
        if table != "Answers" or record.get("jurisdictionsAlpha3Code") not in excluded
    )


def _hash(text: str) -> int:
    return int(hashlib.sha256(text.encode()).hexdigest(), 16)


def _sample(records: list[Record], size: int, salt: str) -> list[Record]:
    return sorted(records, key=lambda record: _hash(salt + record["id"]))[:size]


def _misspell(title: str) -> str:
    """Swap two letters inside the longest word."""
    word = max(re.findall(r"[^\W\d_]+", title), key=len)
    middle = len(word) // 2
    return title.replace(word, word[: middle - 1] + word[middle] + word[middle - 1] + word[middle + 1 :], 1)


def _unaccent(text: str) -> str:
    return "".join(char for char in unicodedata.normalize("NFD", text) if not unicodedata.combining(char))


def _is(record_id: str) -> Callable[[Record], bool]:
    return lambda record: record["id"] == record_id


def known_item_cases(corpus: dict[str, list[Record]]) -> list[Case]:
    def is_searchable(title: str) -> bool:
        return len([word for word in tokenize(title) if word not in STOP_WORDS]) >= LONG_TITLE_WORDS

    decisions = [d for d in corpus["Court Decisions"] if is_searchable(d.get("caseTitle") or "")]
    titles: dict[str, int] = {}
    for decision in decisions:
        titles[decision["caseTitle"]] = titles.get(decision["caseTitle"], 0) + 1
    decisions = [decision for decision in decisions if titles[decision["caseTitle"]] == 1]
    versus = [d for d in decisions if re.search(r"\sv\.?\s", d["caseTitle"]) and d.get("jurisdictions")]
    accented = [d for d in decisions if d["caseTitle"] != _unaccent(d["caseTitle"])]
    wordy = [d for d in decisions if len(max(re.findall(r"[^\W\d_]+", d["caseTitle"]) or [""], key=len)) >= 7]
    literature = [x for x in corpus["Literature"] if x.get("author") and is_searchable(x["title"])]

    cases = [Case("case title", d["caseTitle"], _is(d["id"])) for d in _sample(decisions, 120, "title")]
    cases += [Case("misspelled title", _misspell(d["caseTitle"]), _is(d["id"])) for d in _sample(wordy, 80, "typo")]
    cases += [Case("title without accents", _unaccent(d["caseTitle"]), _is(d["id"])) for d in _sample(accented, 60, "accent")]
    cases += [Case("citation", d["caseCitation"], _is(d["id"])) for d in _sample(decisions, 60, "citation")]
    cases += [
        Case(
            "party and jurisdiction",
            f"{re.split(r'\sv\.?\s', d['caseTitle'])[0]} {d['jurisdictions'].split(' | ')[0]}",
            _is(d["id"]),
        )
        for d in _sample(versus, 80, "party")
    ]
    for work in _sample(literature, 80, "literature"):
        surname = re.split(r"[,;]", work["author"])[0]
        words = sorted({w for w in re.findall(r"[^\W\d_]+", work["title"]) if len(w) > 4}, key=lambda w: (-len(w), w))[:2]
        cases.append(Case("author and title words", " ".join([surname, *words]), _is(work["id"])))
    return cases


def _about(theme: str = "", jurisdiction: str = "", table: str = "", text: str = "") -> Callable[[Record], bool]:
    """Records whose curated fields match every given value; an answer of "No data" never does."""

    def matches(record: Record) -> bool:
        names = record.get("jurisdictions") or ""
        return (
            (not theme or re.search(theme, record.get("themes") or "", re.IGNORECASE) is not None)
            and (not jurisdiction or jurisdiction in names.split(" | "))
            and (not table or record["sourceTable"] == table)
            and (not text or re.search(text, json.dumps(record, ensure_ascii=False), re.IGNORECASE) is not None)
            and "no data" not in str(record.get("answer") or "").lower()
        )

    return matches


def _titled(phrase: str) -> Callable[[Record], bool]:
    """Records that are about the phrase, judged by their having it in their title."""
    return lambda record: (
        phrase in " ".join(tokenize(f"{record.get('title') or record.get('titleInEnglish') or record.get('name') or ''}"))
    )


UK, USA = "United Kingdom", "United States of America"

TOPIC_CASES = [
    Case("theme alone", "party autonomy", _titled("party autonomy")),
    Case("theme alone", "public policy", _titled("public policy")),
    Case("theme alone", "mandatory rules", _titled("mandatory")),
    Case("theme alone", "overriding mandatory provisions", _titled("mandatory")),
    Case("theme alone", "choice of law", _titled("choice of law")),
    Case("theme alone", "Hague Principles", _titled("principles")),
    Case("theme alone", "arbitration", _titled("arbitra")),
    Case("theme alone", "lex mercatoria", _titled("lex mercatoria")),
    Case("theme alone", "non-state law", _titled("non state law")),
    Case("theme alone", "floating choice of law", _titled("floating")),
    Case("theme alone", "private international law", _titled("private international law")),
    Case("topic", "UK party autonomy", _about("party autonomy|freedom of choice", UK)),
    Case("topic", "tacit choice Switzerland", _about("tacit", "Switzerland")),
    Case("topic", "swiss tacit choice", _about("tacit", "Switzerland")),
    Case("topic", "implied choice of law England", _about("tacit", UK)),
    Case("topic", "implied choice Australia", _about("tacit", "Australia")),
    Case("topic", "French overriding mandatory rules", _about("mandatory", "France")),
    Case("topic", "lois de police France", _about("mandatory", "France")),
    Case("topic", "mandatory rules Germany", _about("mandatory", "Germany")),
    Case("topic", "mandatry rules Japan", _about("mandatory", "Japan")),
    Case("topic", "ordre public Brazil", _about("public policy", "Brazil")),
    Case("topic", "public policy exception in India", _about("public policy", "India")),
    Case("topic", "Chinese public policy", _about("public policy", "China (Mainland)")),
    Case("topic", "can parties choose non-state law in Brazil?", _about(jurisdiction="Brazil", text="non-state")),
    Case("topic", "lex mercatoria Paraguay", _about(jurisdiction="Paraguay", text="non-state")),
    Case("topic", "depecage Italy", _about(jurisdiction="Italy", text="different laws for different parts|d[eé]pe[cç]age")),
    Case("topic", "splitting the contract different laws Spain", _about(jurisdiction="Spain", text="different laws")),
    Case("topic", "what happens in Argentina if the parties did not choose a law?", _about("absence", "Argentina")),
    Case("topic", "absence of choice Canada", _about("absence", "Canada")),
    Case("topic", "closest connection South Africa", _about("absence", "South Africa")),
    Case("topic", "arbitraton Singapore", _about("arbitration", "Singapore")),
    Case("topic", "USA arbitration choice of law", _about("arbitration", USA)),
    Case("topic", "American consumer contracts", _about("consumer", USA)),
    Case("topic", "employment contract choice of law", _about("employment")),
    Case("topic", "consumer contracts", _about("consumer")),
    Case("topic", "Swiss Private International Law Act", _is("DI-CHE-148")),
    Case("topic", "PILA", _is("DI-CHE-148")),
    Case("topic", "Rome I Regulation", _titled("593 2008")),
    Case("topic", "Rome I article 3", _titled("593 2008")),
    Case("topic", "German Civil Code", _is("DI-DEU-193")),
    Case("topic", "Peruvian Civil Code", _is("DI-PER-128")),
    Case("topic", "ICC arbitration rules", _is("AR-20")),
    Case("topic", "CISG", _about(text="CISG|International Sale of Goods")),
    Case("topic", "Bundesgerichtshof", _about(jurisdiction="Germany", table="Court Decisions")),
    Case("topic", "swizerland", _about(jurisdiction="Switzerland")),
    Case("topic", "Spanish court decisions tacit choice", _about("tacit", "Spain")),
]
"""Questions a choice of law researcher asks, with relevance read from curated fields rather than from any ranking."""


def _score(case: Case, results: list[Record]) -> Score:
    relevant = [case.relevant(record) for record in results[:TOP]]
    first = relevant.index(True) + 1 if any(relevant) else 0
    precision = mean(relevant) if relevant else 0.0
    return Score(1 / first if first else 0.0, precision, bool(first), not results)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--split", choices=["dev", "test", "all"], default="dev")
    parser.add_argument("--refresh", action="store_true", help="fetch records and live answers again")
    parser.add_argument("--show-misses", action="store_true", help="list queries this checkout answers worse or not at all")
    args = parser.parse_args()

    with httpx2.Client(headers={"User-Agent": "cold-search-eval"}) as client:
        corpus = _cached("records", args.refresh, lambda: _fetch_records(client))
        cases = known_item_cases(corpus) + TOPIC_CASES

        def ask(case: Case) -> list[Record]:
            return _get(client, "/search/", {"search_string": case.query, "page_size": TOP})["results"]

        def ask_all() -> dict[str, list[Record]]:
            with ThreadPoolExecutor(3) as pool:
                return dict(zip((case.query for case in cases), pool.map(ask, cases), strict=True))

        live = _cached("live", args.refresh, ask_all)
        if any(case.query not in live for case in cases):
            live = _cached("live", True, ask_all)

    if args.split != "all":
        cases = [case for case in cases if (_hash(case.query) % 2 == 0) == (args.split == "dev")]

    started = time.perf_counter()
    index = build_index(corpus)
    print(f"Indexed {len(index)} records in {time.perf_counter() - started:.1f}s")

    originals = {(table, number): r for table in TABLES for number, r in enumerate(corpus[table], start=1)}
    durations: list[float] = []
    rows: list[tuple[Case, Score, Score, list[Record]]] = []
    for case in cases:
        started = time.perf_counter()
        page = index.search(case.query, page_size=TOP)
        durations.append(time.perf_counter() - started)
        results = [originals[hit.source_table, hit.record_id] for hit in page.hits]
        rows.append((case, _score(case, live[case.query]), _score(case, results), results))

    durations.sort()
    print(f"Median query {durations[len(durations) // 2] * 1000:.0f} ms, slowest {durations[-1] * 1000:.0f} ms\n")
    print(
        f"{'':26}{'cases':>6}  {'first result':>14}  {'in top 10':>14}  {'MRR':>14}  {'relevant in 10':>14}  {'no results':>14}"
    )
    for kind in [*dict.fromkeys(case.kind for case in cases), "all"]:
        chosen = [(old, new) for case, old, new, _ in rows if kind in (case.kind, "all")]

        def cell(value: Callable[[Score], float], chosen: list[tuple[Score, Score]] = chosen) -> str:
            return f"{mean(value(old) for old, _ in chosen):5.0%} → {mean(value(new) for _, new in chosen):5.0%}"

        cells = [
            cell(lambda score: score.reciprocal_rank == 1),
            cell(lambda score: score.found),
            cell(lambda score: score.reciprocal_rank),
            cell(lambda score: score.precision) if kind in OPEN_KINDS else "",
            cell(lambda score: score.empty),
        ]
        print(f"{kind:26}{len(chosen):6}  " + "  ".join(f"{text:>14}" for text in cells))

    if args.show_misses:
        for case, old, new, results in rows:
            fewer_relevant = case.kind in OPEN_KINDS and new.precision < old.precision
            if not new.found or new.reciprocal_rank < old.reciprocal_rank or fewer_relevant:
                print(f"\n{case.kind}: {case.query!r}  MRR {old.reciprocal_rank:.2f} → {new.reciprocal_rank:.2f}")
                for record in results[:5]:
                    title = next(
                        (record[key] for key in ("caseTitle", "title", "titleInEnglish", "question") if record.get(key)), ""
                    )
                    print(f"    {record['id']:16} {str(title)[:90]!r}")


if __name__ == "__main__":
    main()
