"""Tests for filling court decisions without a summary from the case analyzer."""

import json
from collections.abc import AsyncGenerator, Sequence
from pathlib import Path
from typing import Any, cast

import httpx2
import pytest
import sqlalchemy as sa

from app.services.moderation_writer import MainDBWriter
from app.services.nocodb import NocoDBService
from scripts import backfill_court_decisions as backfill

RECORD_ID = 554


def analysis(**changes: Any) -> dict[str, Any]:
    steps = {
        "jurisdiction": {
            "legal_system_type": "Common-law jurisdiction",
            "precise_jurisdiction": "Australia",
            "jurisdiction_code": "AUS",
            "confidence": "high",
            "reasoning": "Victorian court",
        },
        "col_extraction": {"col_sections": ["First passage.", "Second passage."]},
        "theme_classification": {"themes": ["Party autonomy"]},
        "case_citation": {"case_citation": "Generated citation [2019] VSCA 290"},
        "relevant_facts": {"relevant_facts": "Generated facts."},
        "pil_provisions": {"pil_provisions": ["NA"]},
        "col_issue": {"col_issue": "Generated issue?"},
        "courts_position": {"courts_position": "Generated position."},
        "obiter_dicta": {"obiter_dicta": "Generated obiter."},
        "dissenting_opinions": {"dissenting_opinions": "NA"},
        "abstract": {"abstract": "Generated abstract."},
    }
    return {
        "id": "CD-AUS-84",
        "record_id": RECORD_ID,
        "jurisdiction": "AUS",
        "complete": True,
        "error": None,
        "steps": {**steps, **changes.pop("steps", {})},
        **changes,
    }


class FakeNocoDB:
    def __init__(self, **values: Any) -> None:
        titles = (*backfill.SUMMARY_FIELDS, backfill.NOTES_FIELD, backfill.UNREVIEWED_FIELD)
        self.row: dict[str, Any] = {**dict.fromkeys(titles), **values}
        self.updates: list[tuple[int, dict[str, Any]]] = []

    def get_row(self, table_id: str, record_id: str, fields: Sequence[str]) -> dict[str, Any]:
        assert record_id == str(RECORD_ID)
        return {field: self.row[field] for field in fields if field in self.row}

    def update_row(self, table_id: str, record_id: int, data: dict[str, Any]) -> dict[str, Any]:
        self.updates.append((record_id, data))
        return {"Id": record_id}


def apply(nocodb: FakeNocoDB, result: dict[str, Any], *, write: bool = True) -> str:
    writer = MainDBWriter(sa.create_engine("sqlite://"))
    return backfill.Backfill(cast(NocoDBService, nocodb), writer).apply(result, write=write)


def test_writes_the_summary_and_its_mark_together() -> None:
    nocodb = FakeNocoDB()

    assert apply(nocodb, analysis()) == "written"

    [(record_id, data)] = nocodb.updates
    notes = data.pop("Internal Notes")
    assert record_id == RECORD_ID
    assert data == {
        "Abstract": "Generated abstract.",
        "Relevant Facts": "Generated facts.",
        "Choice of Law Issue": "Generated issue?",
        "Court's Position": "Generated position.\n\nObiter Dicta: Generated obiter.",
        "Quote": "First passage.\n\nSecond passage.",
        "Unreviewed AI Summary": True,
    }
    assert "Party autonomy" in notes
    assert backfill.MODEL_NOTE in notes


@pytest.mark.parametrize(
    "answer",
    [
        "None. No judge dissented or gave separate concurring reasons on the choice-of-law method.",
        "No dissenting opinion addresses choice of law.",
        "There is no dissent.",
        "None",
    ],
)
def test_leaves_out_an_answer_that_there_is_no_dissent(answer: str) -> None:
    nocodb = FakeNocoDB()

    apply(nocodb, analysis(steps={"dissenting_opinions": {"dissenting_opinions": answer}}))

    position = nocodb.updates[0][1]["Court's Position"]
    assert position == "Generated position.\n\nObiter Dicta: Generated obiter."


@pytest.mark.parametrize(
    "opinion",
    ["Kirby J would have applied the law of Timor-Leste.", "None of the majority's reasons persuaded Kirby J."],
)
def test_keeps_a_dissent(opinion: str) -> None:
    nocodb = FakeNocoDB()

    apply(nocodb, analysis(steps={"dissenting_opinions": {"dissenting_opinions": opinion}}))

    assert nocodb.updates[0][1]["Court's Position"].endswith(f"Dissenting Opinions: {opinion}")


def test_leaves_lone_paragraph_numbers_out_of_the_quote() -> None:
    nocodb = FakeNocoDB()
    sections = [
        "Clause 17 provides:\n\n9\n\nWe also note clause 19.1.",
        "58\n\n59\n\n60\n\nAs to the second proposition, 3 terms apply.\n\n[61]",
    ]

    apply(nocodb, analysis(steps={"col_extraction": {"col_sections": sections}}))

    assert nocodb.updates[0][1]["Quote"] == (
        "Clause 17 provides:\n\nWe also note clause 19.1.\n\nAs to the second proposition, 3 terms apply."
    )


@pytest.mark.parametrize(
    ("quote", "cleaned"),
    [
        (
            "根据《中华人民共和国涉外民事关系\n\n下载日期：2025-07-22\n\n法律适用法》",
            "根据《中华人民共和国涉外民事关系法律适用法》",
        ),
        ("应适用澳门法。\n\n下载日期：2025-07-22\n\n典型意义", "应适用澳门法。\n\n典型意义"),
        ("下载日期：2025-07-22\n\n裁判结果", "裁判结果"),
        ("provides:\n\n# Consideration of the ground\n\nThe judge", "provides:\n\nConsideration of the ground\n\nThe judge"),
        ("Invoice #12 was unpaid.", "Invoice #12 was unpaid."),
    ],
)
def test_leaves_traces_of_the_pdf_out_of_the_quote(quote: str, cleaned: str) -> None:
    assert backfill.clean_quote(quote) == cleaned


def test_a_dry_run_writes_nothing() -> None:
    nocodb = FakeNocoDB()

    assert apply(nocodb, analysis(), write=False) == "would write"
    assert nocodb.updates == []


def test_keeps_existing_notes() -> None:
    nocodb = FakeNocoDB(**{"Internal Notes": "Check the date."})

    apply(nocodb, analysis())

    assert nocodb.updates[0][1]["Internal Notes"].startswith("Check the date.\n\n")


def test_leaves_a_record_with_any_summary_alone() -> None:
    nocodb = FakeNocoDB(Abstract="Written by a person.")

    assert apply(nocodb, analysis()) == "skipped: already has Abstract"
    assert nocodb.updates == []


def test_a_placeholder_is_not_a_summary() -> None:
    assert apply(FakeNocoDB(Abstract="NA", Quote=" "), analysis()) == "written"


def test_refuses_to_write_without_the_mark() -> None:
    nocodb = FakeNocoDB()
    del nocodb.row["Unreviewed AI Summary"]

    with pytest.raises(RuntimeError, match="Unreviewed AI Summary"):
        apply(nocodb, analysis())
    assert nocodb.updates == []


@pytest.mark.parametrize(
    ("result", "reason"),
    [
        (analysis(jurisdiction="NZL"), "the PDF is from AUS, the record from NZL"),
        (analysis(complete=False, error="abstract: failed"), "analysis incomplete (abstract: failed)"),
        (
            analysis(steps={"jurisdiction": {"legal_system_type": "No court decision", "jurisdiction_code": "AUS"}}),
            "the PDF is not a court decision",
        ),
    ],
)
def test_holds_back_what_a_person_should_see_first(result: dict[str, Any], reason: str) -> None:
    nocodb = FakeNocoDB()

    assert apply(nocodb, result) == f"held back: {reason}"
    assert nocodb.updates == []


def test_the_last_line_of_a_decision_wins(tmp_path: Path) -> None:
    file = tmp_path / "results.jsonl"
    file.write_text('{"id": "CD-1", "complete": false}\n{"id": "CD-1", "complete": true}\n')

    assert backfill.read_rows(file) == {"CD-1": {"id": "CD-1", "complete": True}}
    assert backfill.read_rows(tmp_path / "missing.jsonl") == {}


@pytest.mark.asyncio
async def test_leaves_out_cold_ids_that_several_records_share() -> None:
    items = [{"id": 1, "coldId": "CD-A"}, {"id": 2, "coldId": "CD-B"}, {"id": 3, "coldId": "CD-B"}]

    def respond(request: httpx2.Request) -> httpx2.Response:
        page = int(request.url.params["page"])
        return httpx2.Response(200, json={"items": items[(page - 1) * 2 : page * 2], "total": 3})

    async with httpx2.AsyncClient(transport=httpx2.MockTransport(respond)) as client:
        targets = await backfill.fetch_targets(client, "https://api.example")

    assert targets == {"CD-A": backfill.Target(1, "CD-A", None)}


def test_chooses_decisions_with_a_pdf_and_no_summary() -> None:
    pdf = '[{"url": "https://example.org/decision.pdf"}]'
    corpus = [
        {"coldid": "CD-A", "officialsourcepdf": pdf, "abstract": None, "quote": "NA"},
        {"coldid": "CD-B", "officialsourcepdf": pdf, "courtsposition": "Written by a person."},
        {"coldid": "CD-C", "officialsourcepdf": None},
    ]

    assert list(backfill.without_summary(corpus)) == ["CD-A"]


@pytest.mark.asyncio
async def test_a_repeated_analysis_reuses_completed_steps(monkeypatch: pytest.MonkeyPatch) -> None:
    received: dict[str, Any] = {}

    async def stream(text: str, cached: dict[str, Any] | None, **options: Any) -> AsyncGenerator[dict[str, Any]]:
        received.update(options, cached=cached)
        yield {"step": "case_citation", "status": "error", "error": "failed"}
        yield {"step": "abstract", "status": "completed", "data": {"abstract": "New."}}
        yield {"step": "analysis_complete", "status": "completed"}

    monkeypatch.setattr(backfill, "analyze_case_streaming", stream)
    previous = analysis(complete=False)

    result = await backfill.analyze(backfill.Target(RECORD_ID, "CD-AUS-84", "AUS"), "text", previous)

    assert received["cached"]["col_issue"] == {"col_issue": "Generated issue?"}
    assert received["jurisdiction_override"].jurisdiction_code == "AUS"
    assert result["complete"]
    assert result["error"] is None
    assert result["steps"]["abstract"] == {"abstract": "New."}
    assert json.loads(json.dumps(result)) == result


@pytest.mark.asyncio
async def test_a_repeated_analysis_detects_an_unknown_jurisdiction_again(monkeypatch: pytest.MonkeyPatch) -> None:
    received: dict[str, Any] = {}

    async def stream(*args: Any, **options: Any) -> AsyncGenerator[dict[str, Any]]:
        received.update(options)
        yield {"step": "analysis_complete", "status": "completed"}

    monkeypatch.setattr(backfill, "analyze_case_streaming", stream)
    unknown = {
        "legal_system_type": "Unknown",
        "precise_jurisdiction": "Unknown",
        "jurisdiction_code": "UNK",
        "confidence": "low",
        "reasoning": "The request failed",
    }

    await backfill.analyze(backfill.Target(RECORD_ID, "CD-AUS-84", "AUS"), "text", analysis(steps={"jurisdiction": unknown}))

    assert received["jurisdiction_override"] is None


@pytest.mark.asyncio
async def test_a_run_stops_when_every_analysis_fails(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    ids = [f"CD-{number}" for number in range(20)]
    analyzed: list[str] = []

    async def fetch_targets(*args: Any) -> dict[str, backfill.Target]:
        return {cold_id: backfill.Target(1, cold_id, "AUS") for cold_id in ids}

    async def fetch_corpus(*args: Any) -> list[dict[str, Any]]:
        return [{"coldid": cold_id, "officialsourcepdf": f"https://example.org/{cold_id}.pdf"} for cold_id in ids]

    async def extract(*args: Any) -> dict[str, Any]:
        return {"text": "x" * 2000, "error": None}

    async def analyze(target: backfill.Target, *args: Any) -> dict[str, Any]:
        analyzed.append(target.cold_id)
        return analysis(id=target.cold_id, complete=False, error="col_extraction: failed")

    monkeypatch.setattr(backfill, "fetch_targets", fetch_targets)
    monkeypatch.setattr(backfill, "fetch_corpus", fetch_corpus)
    monkeypatch.setattr(backfill, "extract", extract)
    monkeypatch.setattr(backfill, "analyze", analyze)
    args = backfill.parse_args(["analyze", "--out", str(tmp_path / "results.jsonl"), "--concurrency", "1"])

    await backfill.run_analyze(args)

    assert len(analyzed) == backfill.MAX_FAILURES_IN_A_ROW


@pytest.mark.asyncio
async def test_an_analysis_that_stops_is_incomplete(monkeypatch: pytest.MonkeyPatch) -> None:
    async def stream(*args: Any, **options: Any) -> AsyncGenerator[dict[str, Any]]:
        yield {"step": "col_extraction", "status": "error", "error": "no sections"}

    monkeypatch.setattr(backfill, "analyze_case_streaming", stream)

    result = await backfill.analyze(backfill.Target(RECORD_ID, "CD-AUS-84", "AUS"), "text", None)

    assert not result["complete"]
    assert result["error"] == "col_extraction: no sections"
