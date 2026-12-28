"""Fill court decisions that have a PDF but no summary with the case analyzer's results.

The results are published without moderation, so every record written is marked with a NocoDB
checkbox that tells readers no person has reviewed it. Works in two steps, each of which can be
repeated and picks up where it stopped:

    uv run python scripts/backfill_court_decisions.py analyze --out backfill/results.jsonl
    uv run python scripts/backfill_court_decisions.py apply --results backfill/results.jsonl

`analyze` gives each decision's published PDF to the case analyzer, as uploading it on the site does.
It reads only what CoLD publishes and never writes to CoLD. `apply` shows what it would write and
writes only with --write. It leaves out the citation, the jurisdiction and the PDF, which the records
already have, and skips every record that has any summary field by then.
"""

import argparse
import asyncio
import json
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx2
import sqlalchemy as sa

from app.case_analyzer import analyze_case_streaming
from app.case_analyzer.resume import jurisdiction_from_analyzer_data, load_cached_results
from app.case_analyzer.steps import AnalysisStep, persisted_key
from app.case_analyzer.validation import is_placeholder_text
from app.config import config
from app.services.moderation_writer import MainDBWriter
from app.services.nocodb import COURT_DECISIONS_TABLE_ID, NocoDBService
from app.services.suggestion_approval import (
    OPINION_LABELS,
    merge_opinions,
    normalize_for_approval,
    prepare_nocodb_data,
)
from scripts.extract_court_decision_texts import extract, pdf_url
from scripts.jev_eval import fetch_corpus

UNREVIEWED_FIELD = "Unreviewed AI Summary"
"""Checkbox that is on while a record's summary is the analyzer's and no person has reviewed it."""

CITATION_FIELD = "Case Citation"
NOTES_FIELD = "Internal Notes"
QUOTE_FIELD = "Quote"
SUMMARY_FIELDS = (
    "Abstract",
    "Relevant Facts",
    "PIL Provisions",
    "Choice of Law Issue",
    "Court's Position",
    QUOTE_FIELD,
)
CORPUS_SUMMARY_KEYS = ("abstract", "relevantfacts", "pilprovisions", "choiceoflawissue", "courtsposition", "quote")
MODEL_NOTE = "CoLD Case Analyzer, backfilled without moderation"
UNKNOWN_JURISDICTION = "Unknown"
MIN_TEXT_CHARS = 1000
NO_OPINION = re.compile(
    r"\s*(none\b\s*([.,:;–—-]|$)|(there (is|are|was|were) )?no "
    r"(judge|justice|member|dissent|minority|separate|obiter|relevant|such)|not (identified|applicable)\b)",
    re.IGNORECASE,
)
"""Start of an answer saying that a judgment has no dissent or obiter, such as "None. No judge dissented"."""
LONE_NUMBER_LINE = re.compile(r"^[ \t]*\[?\d{1,3}\]?\.?[ \t]*(\n+|\Z)", re.MULTILINE)
"""A paragraph number that the PDF reader separated from its paragraph."""
DOWNLOAD_FOOTER = re.compile(r"(?P<before>\S?)\s*下载日期：\d{4}-\d{2}-\d{2}\s*")
"""The page footer of PDFs from the Chinese database PKULaw, with the character before it."""
HEADING_MARK = re.compile(r"^#{1,6} +", re.MULTILINE)
"""Markdown the PDF reader puts before a heading, which the website would show as it is."""
MAX_FAILURES_IN_A_ROW = 5
"""Failures after which a run stops: the cause is then the API key or service, not the decisions."""
PAGE_SIZE = 250


@dataclass(frozen=True)
class Target:
    """A published court decision to analyze."""

    record_id: int
    cold_id: str
    jurisdiction: str | None


def is_empty(value: Any) -> bool:
    """Whether a field holds nothing a reader would miss: blank, or a placeholder such as "NA"."""
    return value is None or not str(value).strip() or is_placeholder_text(str(value))


def read_rows(path: Path) -> dict[str, dict[str, Any]]:
    """Return the JSON lines of a file by their `id`, the last line of an id winning."""
    if not path.exists():
        return {}
    rows = (json.loads(line) for line in path.read_text().splitlines() if line.strip())
    return {row["id"]: row for row in rows}


async def fetch_targets(client: httpx2.AsyncClient, api_base: str) -> dict[str, Target]:
    """Return the published court decisions by CoLD ID, without the IDs that several records share."""
    items: list[dict[str, Any]] = []
    page = 1
    while True:
        response = await client.get(
            f"{api_base}/api/v1/entities/court-decisions", params={"page": page, "page_size": PAGE_SIZE}
        )
        response.raise_for_status()
        body = response.json()
        items += body["items"]
        if not body["items"] or len(items) >= body["total"]:
            break
        page += 1
    uses = Counter(item["coldId"] for item in items)
    return {
        item["coldId"]: Target(item["id"], item["coldId"], item.get("jurisdictionsAlpha3Code"))
        for item in items
        if uses[item["coldId"]] == 1
    }


def without_summary(corpus: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Return the published decisions that have a PDF and no summary field, by CoLD ID."""
    return {
        record["coldid"]: record
        for record in corpus
        if pdf_url(record.get("officialsourcepdf")) and all(is_empty(record.get(key)) for key in CORPUS_SUMMARY_KEYS)
    }


async def analyze(target: Target, text: str, previous: dict[str, Any] | None) -> dict[str, Any]:
    """Run the analyzer on a decision, reusing the steps an earlier run completed.

    An unknown jurisdiction is detected again, because the analyzer also answers that when its request fails.
    """
    steps: dict[str, Any] = dict((previous or {}).get("steps") or {})
    jurisdiction_key = persisted_key(AnalysisStep.JURISDICTION_DETECTION)
    if (steps.get(jurisdiction_key) or {}).get("precise_jurisdiction") == UNKNOWN_JURISDICTION:
        del steps[jurisdiction_key]
    complete = False
    error: str | None = None
    async for event in analyze_case_streaming(
        text,
        load_cached_results(steps),
        jurisdiction_override=jurisdiction_from_analyzer_data(steps),
        file_name=f"{target.cold_id}.pdf",
    ):
        if event["step"] == AnalysisStep.ANALYSIS_COMPLETE:
            complete = True
        elif event["status"] == "completed":
            steps[persisted_key(event["step"])] = event["data"]
        elif event["status"] == "error" and event["step"] != AnalysisStep.CASE_CITATION:
            error = f"{event['step']}: {event['error']}"
    return {
        "id": target.cold_id,
        "record_id": target.record_id,
        "jurisdiction": target.jurisdiction,
        "complete": complete,
        "error": None if complete else error or "the analysis stopped early",
        "steps": steps,
    }


def hold_reason(result: dict[str, Any]) -> str | None:
    """Return why a result needs a person before it is published, or None when it can be written.

    A decision whose text names another country than the record is most likely the wrong PDF.
    """
    if not result["complete"]:
        return f"analysis incomplete ({result['error']})"
    detected = result["steps"].get(persisted_key(AnalysisStep.JURISDICTION_DETECTION)) or {}
    if detected.get("legal_system_type") == "No court decision":
        return "the PDF is not a court decision"
    if detected.get("jurisdiction_code") != result["jurisdiction"]:
        return f"the PDF is from {detected.get('jurisdiction_code')}, the record from {result['jurisdiction']}"
    return None


def clean_quote(quote: str) -> str:
    """Return a quote without what the PDF reader added to the judgment's text.

    A sentence that a download footer interrupts is joined again; between paragraphs the break stays.
    """

    def join(footer: re.Match[str]) -> str:
        before = footer["before"]
        return before + ("\n\n" if before in "。！？；：" else "")

    quote = DOWNLOAD_FOOTER.sub(join, quote)
    return HEADING_MARK.sub("", LONE_NUMBER_LINE.sub("", quote)).strip()


def proposed_fields(writer: MainDBWriter, result: dict[str, Any]) -> dict[str, Any]:
    """Return the NocoDB fields an analysis fills, named and formatted as approving it would.

    Leaves out what a moderator would remove: answers that there is no dissent or obiter, and traces of the PDF.
    """
    normalized, _ = normalize_for_approval({"id": result["id"], "payload": result["steps"], "model": MODEL_NOTE})
    data = writer.prepare_case_analyzer_for_court_decisions(normalized)
    values = prepare_nocodb_data(writer, data)
    fields = merge_opinions(
        {title: value for title, value in values.items() if title not in OPINION_LABELS or not NO_OPINION.match(str(value))}
    )
    if quote := fields.get(QUOTE_FIELD):
        fields[QUOTE_FIELD] = clean_quote(str(quote))
    return {title: value for title, value in fields.items() if title in (*SUMMARY_FIELDS, NOTES_FIELD)}


class Backfill:
    """Writes analyses to court decisions that still have no summary, marking each as unreviewed."""

    def __init__(self, nocodb: NocoDBService, writer: MainDBWriter) -> None:
        self._nocodb = nocodb
        self._writer = writer

    def apply(self, result: dict[str, Any], *, write: bool) -> str:
        """Write one analysis, or only check that it could be written, and return the outcome.

        The summary and its mark go in one request, so a summary is never saved without the mark.

        Raises:
            RuntimeError: NocoDB did not return a field, such as a mark that does not exist yet.
            WriteOutcomeUnknownError: the record may or may not have been saved.
        """
        if reason := hold_reason(result):
            return f"held back: {reason}"
        fields = proposed_fields(self._writer, result)
        if not any(title in SUMMARY_FIELDS for title in fields):
            return "held back: the analysis has no summary"

        wanted = [*SUMMARY_FIELDS, NOTES_FIELD, UNREVIEWED_FIELD]
        row = self._nocodb.get_row(COURT_DECISIONS_TABLE_ID, str(result["record_id"]), wanted)
        if missing := [title for title in wanted if title not in row]:
            raise RuntimeError(f"NocoDB did not return {', '.join(missing)} of {result['id']}")
        if filled := [title for title in SUMMARY_FIELDS if not is_empty(row[title])]:
            return f"skipped: already has {', '.join(filled)}"

        if not is_empty(row[NOTES_FIELD]):
            fields[NOTES_FIELD] = f"{str(row[NOTES_FIELD]).strip()}\n\n{fields.get(NOTES_FIELD, '')}".strip()
        if not write:
            return "would write"
        self._nocodb.update_row(COURT_DECISIONS_TABLE_ID, result["record_id"], {**fields, UNREVIEWED_FIELD: True})
        return "written"


async def run_analyze(args: argparse.Namespace) -> None:
    results = read_rows(args.out)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    semaphore = asyncio.Semaphore(args.concurrency)
    outcomes: Counter[str] = Counter()
    failures_in_a_row = 0

    async with httpx2.AsyncClient(timeout=120.0, follow_redirects=True) as client:
        targets = await fetch_targets(client, args.api_base)
        records = without_summary(await fetch_corpus(args.api_base))
        chosen = [cold_id for cold_id in (args.ids or records) if not (results.get(cold_id) or {}).get("complete")]

        async def run(cold_id: str) -> None:
            nonlocal failures_in_a_row
            target = targets.get(cold_id)
            if target is None:
                outcomes["skipped: unknown or shared CoLD ID"] += 1
                return
            if cold_id not in records:
                outcomes["skipped: has a summary or no PDF"] += 1
                return
            async with semaphore:
                if failures_in_a_row >= MAX_FAILURES_IN_A_ROW:
                    outcomes["not started: too many failures in a row"] += 1
                    return
                document = await extract(client, records[cold_id], args.site)
                if document["error"] or len(document["text"].strip()) < MIN_TEXT_CHARS:
                    outcomes["skipped: unreadable PDF"] += 1
                    print(f"{cold_id}: skipped ({document['error'] or 'too little text in the PDF'})", flush=True)
                    return
                result = await analyze(target, document["text"], results.get(cold_id))
            with args.out.open("a") as out:
                out.write(json.dumps(result, ensure_ascii=False) + "\n")
            failures_in_a_row = 0 if result["complete"] else failures_in_a_row + 1
            outcome = "analyzed" if result["complete"] else "incomplete"
            outcomes[outcome] += 1
            print(f"{cold_id}: {outcome}{'' if result['complete'] else f' ({result["error"]})'}", flush=True)

        await asyncio.gather(*(run(cold_id) for cold_id in chosen[: args.limit]))
    report(outcomes)


def run_apply(args: argparse.Namespace) -> None:
    if not config.NOCODB_BASE_URL or not config.NOCODB_API_TOKEN:
        raise SystemExit("NOCODB_BASE_URL and NOCODB_API_TOKEN must be set in backend/.env")
    results = read_rows(args.results)
    chosen = [results[cold_id] for cold_id in (args.ids or results)][: args.limit]
    writer = MainDBWriter(sa.create_engine("sqlite://"))
    backfill = Backfill(NocoDBService(config.NOCODB_BASE_URL, config.NOCODB_API_TOKEN), writer)
    outcomes: Counter[str] = Counter()
    for result in chosen:
        outcome = backfill.apply(result, write=args.write)
        outcomes[outcome.split(" (")[0]] += 1
        print(f"{result['id']}: {outcome}", flush=True)
    report(outcomes)


def report(outcomes: Counter[str]) -> None:
    print("\n" + "\n".join(f"{count:>5}  {outcome}" for outcome, count in outcomes.most_common()))


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)

    analyze_parser = commands.add_parser("analyze", help="run the case analyzer and store its results in a file")
    analyze_parser.add_argument("--out", type=Path, required=True)
    analyze_parser.add_argument("--api-base", default="https://api.cold.global")
    analyze_parser.add_argument("--site", default="https://cold.global", help="site that serves the PDFs")
    analyze_parser.add_argument("--concurrency", type=int, default=4)

    apply_parser = commands.add_parser("apply", help="write stored results to NocoDB")
    apply_parser.add_argument("--results", type=Path, required=True)
    apply_parser.add_argument("--write", action="store_true", help="save the changes instead of only listing them")

    for command in (analyze_parser, apply_parser):
        command.add_argument("--ids", nargs="+", help="only these CoLD IDs")
        command.add_argument("--limit", type=int, default=None)
    return parser.parse_args(argv)


def main() -> None:
    args = parse_args()
    if args.command == "analyze":
        asyncio.run(run_analyze(args))
    else:
        run_apply(args)


if __name__ == "__main__":
    main()
