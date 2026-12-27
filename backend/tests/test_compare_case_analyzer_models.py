"""Tests for the scoring and OpenRouter replay of the model comparison script."""

import argparse
import asyncio
import json
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import httpx2
import openai
import pytest
from agents import Agent, Runner

from app.case_analyzer.config import TASK_MODELS, TaskModel
from app.case_analyzer.tools.models import JurisdictionOutput
from app.config import config
from scripts import compare_case_analyzer_models as comparison

RECORD: dict[str, Any] = {
    "jurisdictionsAlpha3Code": "CHE",
    "caseCitation": "Federal Court, 18.04.2024 - 4A_15/2024",
    "quote": "Rec. 3.2.\nDie Vorinstanz stellte fest, dass kein übereinstimmender Wille der Parteien vorliegt und legte aus.",
    "pilProvisions": "Art. 116 PILA",
    "relations": {"themes": [{"theme": "Overriding mandatory rules"}, {"theme": "Codification"}]},
}


@pytest.mark.parametrize(
    ("task", "output", "expected"),
    [
        ("jurisdiction_classification", {"jurisdiction_code": "CHE"}, 1.0),
        ("case_citation", {"case_citation": "4A_15/2024"}, 1.0),
        ("case_citation", {"case_citation": "Federal Court, 4A_15/2024, 18.04.2024", "identifier": "4A_15/2024"}, 1.0),
        ("case_citation", {"case_citation": "NA"}, 0.0),
        ("themes", {"themes": ["Mandatory rules"]}, 1.0),
        ("themes", {"themes": ["Mandatory rules", "Party autonomy"]}, 2 / 3),
        ("pil_provisions", {"pil_provisions": ["Art. 116 IPRG"]}, 1.0),
        ("pil_provisions", {"pil_provisions": []}, 0.0),
        ("col_section_fallback", {"col_sections": [RECORD["quote"].replace("fest,", "fest")]}, 1.0),
        ("col_section_fallback", {"col_sections": ["Ein anderer Absatz über Kosten."]}, 0.0),
        ("col_issue", {"col_issue": "Which law governs?"}, None),
    ],
)
def test_scores_answers_against_the_published_record(task: str, output: dict[str, Any], expected: float | None) -> None:
    assert comparison.score(task, output, RECORD) == expected


def test_candidate_needs_a_known_effort() -> None:
    assert comparison.parse_candidate("vendor/model-1@none") == TaskModel("vendor/model-1", "none")
    with pytest.raises(argparse.ArgumentTypeError):
        comparison.parse_candidate("gpt-6-luna")
    with pytest.raises(argparse.ArgumentTypeError):
        comparison.parse_candidate("gpt-6-luna@extreme")


@pytest.mark.asyncio
async def test_openrouter_replays_earlier_turns_instead_of_referencing_them(monkeypatch: pytest.MonkeyPatch) -> None:
    bodies: list[dict[str, Any]] = []

    def respond(request: httpx2.Request) -> httpx2.Response:
        bodies.append(json.loads(request.content))
        turn = len(bodies)
        message = {
            "type": "message",
            "id": f"message-{turn}",
            "status": "completed",
            "role": "assistant",
            "content": [{"type": "output_text", "text": f"answer {turn}", "annotations": []}],
        }
        usage = {
            "input_tokens": 1_000_000,
            "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
            "output_tokens": 0,
            "output_tokens_details": {"reasoning_tokens": 0},
            "total_tokens": 1_000_000,
        }
        return httpx2.Response(
            200,
            json={
                "id": f"response-{turn}",
                "object": "response",
                "created_at": 0,
                "model": "vendor/model",
                "status": "completed",
                "output": [message],
                "parallel_tool_calls": True,
                "tool_choice": "auto",
                "tools": [],
                "usage": usage,
            },
        )

    monkeypatch.setitem(comparison.PRICES, "vendor/model", comparison.Price(2.0, 2.0, 2.0, 2.0))
    client = openai.AsyncOpenAI(api_key="test", http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(respond)))
    agent = Agent(name="extractor", model=comparison.OpenRouterModel("vendor/model", client))
    meter = comparison.Meter()
    token = comparison._meter.set(meter)
    try:
        first = await Runner.run(agent, "first question")
        await Runner.run(agent, "second question", previous_response_id=first.last_response_id)
    finally:
        comparison._meter.reset(token)

    assert "previous_response_id" not in bodies[1]
    assert bodies[1]["provider"] == comparison.OPENROUTER_PROVIDER
    assert [item["role"] for item in bodies[1]["input"]] == ["user", "assistant", "user"]
    assert meter.requests == 2
    assert meter.cost == pytest.approx(4.0)


@pytest.mark.asyncio
async def test_swallowed_api_error_fails_the_run_instead_of_scoring_the_fallback() -> None:
    client = openai.AsyncOpenAI(
        api_key="test",
        max_retries=0,
        http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(lambda _: httpx2.Response(401, json={}))),
    )

    async def fall_back() -> JurisdictionOutput:
        with pytest.raises(openai.AuthenticationError):
            await Runner.run(Agent(name="detector", model=comparison.MeteredModel("gpt-6-luna", client)), "text")
        return JurisdictionOutput(
            legal_system_type="Unknown", precise_jurisdiction="Unknown", jurisdiction_code="UNK", confidence="low", reasoning=""
        )

    run, output = await comparison.run_task(
        "CD-1", "jurisdiction_classification", TaskModel("gpt-6-luna", "none"), fall_back, RECORD
    )

    assert run.error is not None
    assert run.error.startswith("AuthenticationError")
    assert run.score is None
    assert output is None


@pytest.mark.asyncio
async def test_decisions_run_together_and_an_unreadable_one_is_skipped(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    both_started = asyncio.Barrier(2)

    def fetch(decision: str, _cache: Path) -> tuple[dict[str, Any], None]:
        if decision == "CD-2":
            raise ValueError("no extractable text")
        return RECORD, None

    async def compare_one(decision: str, *_args: Any) -> list[comparison.TaskRun]:
        await asyncio.wait_for(both_started.wait(), timeout=5)
        return [comparison.TaskRun(decision, "themes", "gpt-6-luna@none", 0.0, comparison.Meter())]

    monkeypatch.setattr(comparison, "fetch_decision", fetch)
    monkeypatch.setattr(comparison, "compare_decision", compare_one)

    runs = await comparison.compare(["CD-1", "CD-2", "CD-3"], {}, tmp_path)

    assert [run.decision for run in runs] == ["CD-1", "CD-3"]


def test_every_configured_task_but_the_audit_of_jev_candidates_is_compared() -> None:
    compared = {task for tasks in comparison.TIERS.values() for task in tasks}
    assert TASK_MODELS.keys() - compared == {"col_section", "legal_system"}


def test_jev_is_off_while_models_are_compared(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    keys: list[str | None] = []

    async def compare(*_args: Any) -> list[comparison.TaskRun]:
        keys.append(config.OPENROUTER_API_KEY)
        return []

    monkeypatch.setattr(config, "OPENROUTER_API_KEY", "key")
    monkeypatch.setattr(comparison, "compare", compare)
    monkeypatch.setattr(comparison, "set_tracing_disabled", MagicMock())
    monkeypatch.setattr(comparison.logfire, "configure", MagicMock())
    monkeypatch.setattr("sys.argv", ["compare", "--output", str(tmp_path)])

    comparison.main()

    assert keys == [None]
    assert config.OPENROUTER_API_KEY == "key"
