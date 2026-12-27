"""Tests for the Jev-first classification steps and their OpenAI fallback."""

import asyncio
import json
import time
from collections.abc import Callable
from typing import Any, get_args
from unittest.mock import AsyncMock, MagicMock, patch

import httpx2
import pytest

from app.case_analyzer import jev
from app.case_analyzer.tools.document_nav import DocumentContext
from app.case_analyzer.tools.jurisdiction_classifier import detect_precise_jurisdiction_with_confidence, jurisdiction_codes
from app.case_analyzer.tools.jurisdiction_detector import (
    detect_legal_system_by_jurisdiction,
    detect_legal_system_type,
    legal_system_from_family,
)
from app.case_analyzer.tools.models import StepResult, Theme, ThemeClassificationOutput
from app.case_analyzer.tools.theme_classifier import classify_themes, jev_theme_probabilities, select_themes
from app.config import config

type InstallJev = Callable[[Callable[[httpx2.Request], httpx2.Response]], None]

DECISION_TEXT = "The Federal Supreme Court held that the parties validly chose Swiss law. " * 3


def _choice(choice: str, confidence: float) -> dict[str, Any]:
    return {"type": "choice", "choice": choice, "confidence": confidence, "probabilities": {choice: confidence}}


def _respond(
    answers: dict[str, Any], requests: list[dict[str, Any]] | None = None
) -> Callable[[httpx2.Request], httpx2.Response]:
    def handler(request: httpx2.Request) -> httpx2.Response:
        if requests is not None:
            requests.append(json.loads(request.content))
        return httpx2.Response(200, json={"model": "jev-1", "answers": answers, "usage": {}})

    return handler


@pytest.fixture
def use_jev(monkeypatch: pytest.MonkeyPatch) -> InstallJev:
    monkeypatch.setattr(config, "OPENROUTER_API_KEY", "test-key")

    def no_backoff(_attempt: int, _retry_after: str | None) -> float:
        return 0.0

    monkeypatch.setattr(jev, "_backoff_seconds", no_backoff)

    def install(handler: Callable[[httpx2.Request], httpx2.Response]) -> None:
        client = httpx2.AsyncClient(base_url="https://jev.test", transport=httpx2.MockTransport(handler))
        monkeypatch.setattr(jev, "_client", client)

    return install


@pytest.mark.asyncio
async def test_ask_jev_is_disabled_without_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "OPENROUTER_API_KEY", None)
    assert await jev.ask_jev("step", "text", {"q": jev.noul_question("?")}) is None


@pytest.mark.asyncio
async def test_ask_jev_returns_none_on_http_error(use_jev: InstallJev) -> None:
    use_jev(lambda _request: httpx2.Response(500, json={"detail": "boom"}))
    assert await jev.ask_jev("step", "text", {"q": jev.noul_question("?")}) is None


@pytest.mark.asyncio
async def test_legal_system_uses_confident_jev_answer(use_jev: InstallJev) -> None:
    requests: list[dict[str, Any]] = []
    use_jev(_respond({"legal_system": _choice("Common-law jurisdiction", 0.95)}, requests))

    with patch("app.case_analyzer.tools.jurisdiction_detector.Runner.run", new=AsyncMock()) as runner:
        result = await detect_legal_system_type("Atlantis", DECISION_TEXT)

    assert result == "Common-law jurisdiction"
    runner.assert_not_awaited()
    body = requests[0]
    assert body["model"] == config.JEV_MODEL
    assert body["state"]["jurisdiction"] == "Atlantis"
    assert set(body["questions"]["legal_system"]["criteria"]) == {
        "Civil-law jurisdiction",
        "Common-law jurisdiction",
        "No court decision",
    }


@pytest.mark.asyncio
async def test_legal_system_falls_back_when_jev_is_unsure(use_jev: InstallJev) -> None:
    use_jev(_respond({"legal_system": _choice("Common-law jurisdiction", 0.55)}))
    fallback = MagicMock(final_output="Civil-law jurisdiction")

    with (
        patch("app.case_analyzer.agent_factory.get_openai_client"),
        patch("app.case_analyzer.tools.jurisdiction_detector.Runner.run", new=AsyncMock(return_value=fallback)) as runner,
    ):
        result = await detect_legal_system_type("Atlantis", DECISION_TEXT)

    assert result == "Civil-law jurisdiction"
    runner.assert_awaited_once()


@pytest.mark.asyncio
async def test_jurisdiction_uses_csv_code_and_mapped_legal_system(use_jev: InstallJev) -> None:
    requests: list[dict[str, Any]] = []
    use_jev(_respond({"jurisdiction": _choice("Switzerland", 0.97)}, requests))

    with (
        patch("app.case_analyzer.tools.jurisdiction_classifier.Runner.run", new=AsyncMock()) as runner,
        patch("app.case_analyzer.tools.jurisdiction_detector.Runner.run", new=AsyncMock()) as legal_system_runner,
    ):
        result = await detect_precise_jurisdiction_with_confidence(DECISION_TEXT)

    runner.assert_not_awaited()
    legal_system_runner.assert_not_awaited()
    assert [set(body["questions"]) for body in requests] == [{"jurisdiction"}]
    assert result.precise_jurisdiction == "Switzerland"
    assert result.jurisdiction_code == "CHE"
    assert result.legal_system_type == "Civil-law jurisdiction"
    assert result.confidence == "high"
    assert result.reasoning.startswith(jev.JEV_REASONING_PREFIX)


@pytest.mark.asyncio
async def test_jurisdiction_asks_legal_system_for_unmapped_jurisdiction(use_jev: InstallJev) -> None:
    requests: list[dict[str, Any]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        questions = json.loads(request.content)["questions"]
        answer = _choice("Aruba", 0.95) if "jurisdiction" in questions else _choice("Civil-law jurisdiction", 0.9)
        return _respond({next(iter(questions)): answer}, requests)(request)

    use_jev(handler)
    result = await detect_precise_jurisdiction_with_confidence(DECISION_TEXT)

    assert [set(body["questions"]) for body in requests] == [{"jurisdiction"}, {"legal_system"}]
    assert requests[1]["state"]["jurisdiction"] == "Aruba"
    assert result.jurisdiction_code == "ABW"
    assert result.legal_system_type == "Civil-law jurisdiction"


@pytest.mark.asyncio
async def test_jurisdiction_keeps_result_when_legal_system_detection_fails(use_jev: InstallJev) -> None:
    use_jev(_respond({"jurisdiction": _choice("Aruba", 0.95)}))

    with (
        patch("app.case_analyzer.agent_factory.get_openai_client"),
        patch("app.case_analyzer.tools.jurisdiction_detector.Runner.run", new=AsyncMock(side_effect=RuntimeError)),
    ):
        result = await detect_precise_jurisdiction_with_confidence(DECISION_TEXT)

    assert result.jurisdiction_code == "ABW"
    assert result.legal_system_type == "Unknown"


def test_usage_becomes_genai_span_attributes() -> None:
    response = jev.SystemOneResponse.model_validate(
        {"model": "jev-1", "answers": {}, "usage": {"input_tokens": 275, "output_tokens": 20, "cost": 0.00003}}
    )
    attributes = jev._usage_attributes(response)
    assert attributes["gen_ai.request.model"] == config.JEV_MODEL
    assert attributes["gen_ai.usage.input_tokens"] == 275
    assert attributes["operation.cost"] == 0.00003
    assert "operation.cost" not in jev._usage_attributes(jev.SystemOneResponse(model="jev-1", answers={}))


def _theme_answers(probabilities: dict[str, float]) -> dict[str, Any]:
    return {theme: {"type": "noul", "noul": probabilities.get(theme, 0.02)} for theme in get_args(Theme)}


@pytest.mark.asyncio
async def test_themes_selects_decisive_jev_answers(use_jev: InstallJev) -> None:
    use_jev(_respond(_theme_answers({"Tacit choice": 0.91})))

    with patch("app.case_analyzer.tools.theme_classifier.run_extractor", new=AsyncMock()) as agent:
        step = await classify_themes(
            DocumentContext(draft_id=1, text=DECISION_TEXT), "Art. 116 PILA", "Civil-law jurisdiction", "Switzerland"
        )

    agent.assert_not_awaited()
    assert step.output.themes == ["Party autonomy", "Tacit choice"]
    assert step.output.reasoning.startswith(jev.JEV_REASONING_PREFIX)
    assert step.evidence["jev_probabilities"]["Party autonomy"] == 0.91


@pytest.mark.asyncio
async def test_themes_send_jev_a_long_section_whole(use_jev: InstallJev) -> None:
    requests: list[dict[str, Any]] = []
    use_jev(_respond(_theme_answers({"Tacit choice": 0.99}), requests))
    section = "x" * (jev.JEV_STATE_MAX_CHARS * 8)

    with patch("app.case_analyzer.tools.theme_classifier.run_extractor", new=AsyncMock()) as agent:
        step = await classify_themes(
            DocumentContext(draft_id=1, text=DECISION_TEXT), section, "Civil-law jurisdiction", "Switzerland"
        )

    agent.assert_not_awaited()
    assert [body["state"] for body in requests] == [section]
    assert step.output.themes == ["Party autonomy", "Tacit choice"]


@pytest.mark.asyncio
async def test_a_section_jev_rejects_as_too_long_goes_to_the_agent(use_jev: InstallJev) -> None:
    use_jev(lambda _request: httpx2.Response(400, json={"error": {"message": "max_tokens_exceeded"}}))
    fallback = StepResult(ThemeClassificationOutput(themes=["Public policy"], confidence="high", reasoning="ok"))

    with patch("app.case_analyzer.tools.theme_classifier.run_extractor", new=AsyncMock(return_value=fallback)):
        step = await classify_themes(
            DocumentContext(draft_id=1, text=DECISION_TEXT), "x" * 500_000, "Civil-law jurisdiction", "Switzerland"
        )

    assert step is fallback


def test_select_themes_reports_the_least_certain_answer() -> None:
    selected, decisiveness = select_themes({"Tacit choice": 0.9, "Public policy": 0.3, "Arbitration": 0.05})
    assert selected == ["Tacit choice"]
    assert decisiveness == pytest.approx(0.7)


@pytest.mark.asyncio
async def test_theme_probabilities_follow_the_hierarchy(use_jev: InstallJev) -> None:
    requests: list[dict[str, Any]] = []
    use_jev(_respond(_theme_answers({"Dépeçage": 0.9, "Freedom of Choice": 0.4}), requests))

    result = await jev_theme_probabilities("The parties chose different laws for the guarantee and the loan.")

    assert result is not None
    _model, probabilities = result
    assert "Party autonomy" not in requests[0]["questions"]
    assert probabilities["Freedom of Choice"] == 0.9
    assert probabilities["Party autonomy"] == 0.9
    question = requests[0]["questions"]["Tacit choice"]
    assert question["instructions"]["theme"]["name"] == "Tacit choice"
    assert set(question["criteria"]) == {"true", "false"}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "probabilities",
    [
        pytest.param({"Party autonomy": 0.97, "Public policy": 0.6}, id="undecided theme"),
        pytest.param({}, id="no theme applies"),
    ],
)
@pytest.mark.asyncio
async def test_themes_fall_back_to_agent(use_jev: InstallJev, probabilities: dict[str, float]) -> None:
    use_jev(_respond(_theme_answers(probabilities)))
    fallback = StepResult(output=ThemeClassificationOutput(themes=["NA"], confidence="high", reasoning="ok"))

    with (
        patch("app.case_analyzer.tools.theme_classifier.run_extractor", new=AsyncMock(return_value=fallback)) as agent,
    ):
        step = await classify_themes(
            DocumentContext(draft_id=1, text=DECISION_TEXT), "Art. 116 PILA", "Civil-law jurisdiction", "Switzerland"
        )

    agent.assert_awaited_once()
    assert step is fallback


@pytest.mark.asyncio
async def test_ask_jev_retries_once_on_timeout(use_jev: InstallJev) -> None:
    calls: list[int] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(1)
        if len(calls) == 1:
            raise httpx2.ReadTimeout("slow", request=request)
        return _respond({"q": {"type": "noul", "noul": 0.9}})(request)

    use_jev(handler)
    response = await jev.ask_jev("step", "text", {"q": jev.noul_question("?")})

    assert response is not None
    assert len(calls) == 2


@pytest.mark.parametrize(
    ("family", "expected"),
    [
        ("Civil Law", "Civil-law jurisdiction"),
        ("Hybrid,Religious Law,Civil Law", "Civil-law jurisdiction"),
        ("Hybrid,Common Law", "Common-law jurisdiction"),
        ("Roman-Dutch Law", None),
        ("Hybrid,Common Law,Civil Law", None),
        ("Supranational Law", None),
        ("", None),
    ],
)
def test_legal_system_from_curated_family(family: str, expected: str | None) -> None:
    assert legal_system_from_family(family) == expected


def test_curated_family_decides_known_jurisdictions() -> None:
    assert detect_legal_system_by_jurisdiction("Quebec (Canada)") == "Civil-law jurisdiction"
    assert detect_legal_system_by_jurisdiction("Canada") == "Common-law jurisdiction"
    assert detect_legal_system_by_jurisdiction("South Africa") is None


@pytest.mark.asyncio
async def test_ask_jev_returns_none_on_unexpected_errors(use_jev: InstallJev) -> None:
    def handler(_request: httpx2.Request) -> httpx2.Response:
        raise RuntimeError("client closed")

    use_jev(handler)
    assert await jev.ask_jev("step", "text", {"q": jev.noul_question("?")}) is None


@pytest.mark.asyncio
async def test_legal_system_uses_the_jurisdiction_step_answer_before_the_llm(use_jev: InstallJev) -> None:
    use_jev(_respond({"legal_system": _choice("Civil-law jurisdiction", 0.5)}))

    with patch("app.case_analyzer.tools.jurisdiction_detector.Runner.run", new=AsyncMock()) as runner:
        result = await detect_legal_system_type("Atlantis", DECISION_TEXT, fallback="Common-law jurisdiction")

    assert result == "Common-law jurisdiction"
    runner.assert_not_awaited()


def test_jurisdictions_fit_in_one_jev_choice() -> None:
    assert len(jurisdiction_codes()) <= jev.MAX_CHOICE_OPTIONS


def test_choice_question_rejects_too_many_options() -> None:
    with pytest.raises(ValueError, match="at most 255"):
        jev.choice_question("?", dict.fromkeys(str(n) for n in range(256)))


def _statuses_then_answer(statuses: list[int], calls: list[int]) -> Callable[[httpx2.Request], httpx2.Response]:
    def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(1)
        if len(calls) <= len(statuses):
            return httpx2.Response(statuses[len(calls) - 1], json={"detail": "busy"})
        return _respond({"q": {"type": "noul", "noul": 0.9}})(request)

    return handler


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [429, 529])
async def test_ask_jev_retries_rate_limits_and_overload(use_jev: InstallJev, status: int) -> None:
    calls: list[int] = []
    use_jev(_statuses_then_answer([status], calls))

    assert await jev.ask_jev("step", "text", {"q": jev.noul_question("?")}) is not None
    assert len(calls) == 2


@pytest.mark.asyncio
async def test_ask_jev_gives_up_after_three_rate_limited_attempts(use_jev: InstallJev) -> None:
    calls: list[int] = []
    use_jev(_statuses_then_answer([429, 429, 429], calls))

    assert await jev.ask_jev("step", "text", {"q": jev.noul_question("?")}) is None
    assert len(calls) == 3


@pytest.mark.asyncio
async def test_ask_jev_does_not_retry_a_rejected_request(use_jev: InstallJev) -> None:
    calls: list[int] = []
    use_jev(_statuses_then_answer([422], calls))

    assert await jev.ask_jev("step", "text", {"q": jev.noul_question("?")}) is None
    assert len(calls) == 1


@pytest.mark.parametrize(
    ("retry_after", "ceiling"),
    [(None, 0.75), ("1", 1.25), ("60", 2.25), ("Wed, 21 Oct 2026 07:28:00 GMT", 0.75)],
)
def test_backoff_honours_retry_after_up_to_a_cap(retry_after: str | None, ceiling: float) -> None:
    assert jev._backoff_seconds(0, retry_after) <= ceiling


@pytest.mark.asyncio
async def test_ask_jev_limits_all_attempts_together(monkeypatch: pytest.MonkeyPatch) -> None:
    async def slow(_client: httpx2.AsyncClient, _body: dict[str, Any]) -> httpx2.Response:
        await asyncio.sleep(5)
        return httpx2.Response(200)

    monkeypatch.setattr(config, "OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(jev, "_TOTAL_TIMEOUT_SECONDS", 0.05)
    monkeypatch.setattr(jev, "_post_with_retries", slow)

    started = time.monotonic()
    assert await jev.ask_jev("step", "text", {"q": jev.noul_question("?")}) is None
    assert time.monotonic() - started < 2


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ({"error": {"message": "Input too long", "metadata": {"input": DECISION_TEXT}}}, "Input too long"),
        ({"detail": "busy"}, "busy"),
        ({"detail": [{"input": DECISION_TEXT}]}, ""),
        ({"error": {"message": "x" * 5000}}, "x" * 300),
        ([DECISION_TEXT], ""),
    ],
)
def test_logged_error_message_leaves_out_the_decision_text(body: Any, expected: str) -> None:
    assert jev._error_message(httpx2.Response(400, json=body)) == expected
    assert jev._error_message(httpx2.Response(502, text="<html>Bad gateway</html>")) == ""
