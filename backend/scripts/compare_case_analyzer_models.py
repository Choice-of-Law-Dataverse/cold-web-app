"""Compare models for the case analyzer on published court decisions.

Runs each task with its configured model and every candidate on the same upstream results, so a
difference in a task's answer comes from that task's model. The configured model's answer feeds the
next task, or the first candidate's when the configured model fails. Candidates are written as
``model@effort``; a name with a slash runs through OpenRouter and needs OPENROUTER_API_KEY in
``backend/.env``.

Example, run from ``backend/``:
    uv run python scripts/compare_case_analyzer_models.py --output ../.context/models \
        --extraction gpt-5.4-nano@none --writing gpt-5.4-mini@none --legal gpt-5.6-terra@medium
"""

import argparse
import asyncio
import json
import random
import re
import time
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Any, cast, get_args, override
from unittest.mock import patch
from urllib.parse import urlparse

import logfire
import openai
import requests
from agents import ItemHelpers, ModelResponse, ModelSettings, TResponseInputItem, set_tracing_disabled
from agents.models.openai_responses import OpenAIResponsesModel
from openai.types.shared import ReasoningEffort
from pydantic_settings import BaseSettings, SettingsConfigDict
from rapidfuzz import fuzz

from app.case_analyzer import agent_factory
from app.case_analyzer.config import TASK_MODELS, TaskModel, get_openai_client, get_task_model
from app.case_analyzer.tools.abstract_generator import extract_abstract
from app.case_analyzer.tools.case_citation_extractor import extract_case_citation
from app.case_analyzer.tools.col_extractor import extract_col_section
from app.case_analyzer.tools.col_issue_extractor import extract_col_issue
from app.case_analyzer.tools.courts_position_extractor import extract_courts_position
from app.case_analyzer.tools.dissenting_opinions_extractor import extract_dissenting_opinions
from app.case_analyzer.tools.document_nav import DocumentContext
from app.case_analyzer.tools.jurisdiction_classifier import detect_precise_jurisdiction_with_confidence
from app.case_analyzer.tools.models import StepResult
from app.case_analyzer.tools.obiter_dicta_extractor import extract_obiter_dicta
from app.case_analyzer.tools.pil_provisions_extractor import extract_pil_provisions
from app.case_analyzer.tools.relevant_facts_extractor import extract_relevant_facts
from app.case_analyzer.tools.theme_classifier import classify_themes
from app.case_analyzer.utils.legal_system import requires_common_law_steps
from app.case_analyzer.utils.pdf_handler import extract_text_from_pdf
from app.case_analyzer.validation import is_placeholder_text

RECORD_URL = "https://api.cold.global/api/v1/search/details"
STORAGE_URL = "https://cold.global/api/storage"
OPENROUTER_URL = "https://openrouter.ai/api/v1"
OPENROUTER_PROVIDER = {"require_parameters": True, "data_collection": "deny"}
USER_AGENT = "cold-model-comparison/1.0"
MIN_TEXT_CHARS = 1000
PARALLEL_DECISIONS = 8

DEFAULT_DECISIONS = (
    "CD-CHE-1319",
    "CD-DEU-362",
    "CD-BRA-170",
    "CD-PER-854",
    "CD-CAN-219",
    "CD-GBR-1167",
    "CD-AUS-106",
    "CD-ZAF-954",
)

TIERS: dict[str, tuple[str, ...]] = {
    "extraction": ("jurisdiction_classification", "col_retrieval", "themes", "case_citation", "pil_provisions"),
    "writing": ("relevant_facts", "abstract"),
    "legal": ("col_section", "col_issue", "courts_position", "obiter_dicta", "dissenting_opinions"),
}

REVIEWED_TASKS: dict[str, tuple[str, str]] = {
    "relevant_facts": ("relevant_facts", "relevantFacts"),
    "abstract": ("abstract", "abstract"),
    "col_issue": ("col_issue", "choiceOfLawIssue"),
    "courts_position": ("courts_position", "courtSPosition"),
    "obiter_dicta": ("obiter_dicta", ""),
    "dissenting_opinions": ("dissenting_opinions", ""),
}


@dataclass(frozen=True)
class Price:
    """US dollars per million tokens."""

    input: float
    cached_input: float
    cache_write: float
    output: float


PRICES: dict[str, Price] = {
    "gpt-5.4-nano": Price(0.20, 0.02, 0.20, 1.25),
    "gpt-5.4-mini": Price(0.75, 0.075, 0.75, 4.50),
    "gpt-5.6-terra": Price(2.00, 0.20, 2.50, 12.00),
    "gpt-6-luna": Price(0.10, 0.01, 0.125, 0.50),
    "gpt-6.1-terra": Price(1.00, 0.05, 1.25, 5.00),
    "gpt-6.2-sol": Price(2.00, 0.10, 2.50, 10.00),
    "gpt-6.3-astra": Price(8.00, 0.40, 10.00, 40.00),
}


class ComparisonSettings(BaseSettings):
    """Settings only the comparison needs, kept out of the application's config."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    OPENROUTER_API_KEY: str | None = None


@dataclass
class Meter:
    """Token use and cost of one task run."""

    requests: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    reasoning_tokens: int = 0
    cost: float = 0.0
    failures: list[str] = field(default_factory=list[str])


@dataclass
class TaskRun:
    """Outcome of one task on one decision with one model."""

    decision: str
    task: str
    model: str
    seconds: float
    meter: Meter
    output: dict[str, Any] = field(default_factory=dict[str, Any])
    error: str | None = None
    score: float | None = None


_overrides: ContextVar[dict[str, TaskModel] | None] = ContextVar("overrides", default=None)
_meter: ContextVar[Meter | None] = ContextVar("meter", default=None)


def task_model(task: str) -> TaskModel:
    """Return the candidate under comparison for a task, or its configured model."""
    return (_overrides.get() or {}).get(task) or get_task_model(task)


def label(model: TaskModel) -> str:
    return f"{model.name}@{model.effort}"


def parse_candidate(value: str) -> TaskModel:
    name, separator, effort = value.rpartition("@")
    allowed = {option for union in get_args(ReasoningEffort) for option in get_args(union)}
    if not separator or not name or effort not in allowed:
        raise argparse.ArgumentTypeError(f"expected model@effort with an effort in {sorted(allowed)}, got {value!r}")
    return TaskModel(name, cast(ReasoningEffort, effort))


class MeteredModel(OpenAIResponsesModel):
    """The analyzer's OpenAI model with token use and cost recorded on the current meter."""

    @override
    async def get_response(self, *args: Any, **kwargs: Any) -> ModelResponse:
        meter = _meter.get()
        try:
            response = await super().get_response(*args, **kwargs)
        except openai.OpenAIError as error:
            if meter is not None:
                meter.failures.append(f"{type(error).__name__}: {error}")
            raise
        if meter is not None:
            usage = response.usage
            cached = usage.input_tokens_details.cached_tokens
            written = usage.input_tokens_details.cache_write_tokens
            price = PRICES[str(self.model)]
            meter.requests += 1
            meter.input_tokens += usage.input_tokens
            meter.output_tokens += usage.output_tokens
            meter.reasoning_tokens += usage.output_tokens_details.reasoning_tokens
            meter.cost += (
                (usage.input_tokens - cached - written) * price.input
                + cached * price.cached_input
                + written * price.cache_write
                + usage.output_tokens * price.output
            ) / 1_000_000
        return response


class OpenRouterModel(MeteredModel):
    """A model behind OpenRouter's stateless Responses API.

    OpenRouter rejects ``previous_response_id``, so earlier turns are replayed from memory instead.
    Requests go only to providers that honour the output schema and do not collect prompts.
    """

    def __init__(self, name: str, client: openai.AsyncOpenAI) -> None:
        super().__init__(model=name, openai_client=client)
        self._turns: dict[str, list[TResponseInputItem]] = {}

    @override
    async def get_response(self, *args: Any, **kwargs: Any) -> ModelResponse:
        previous = kwargs["previous_response_id"]
        items = [*self._turns.get(previous or "", []), *ItemHelpers.input_to_new_input_list(kwargs["input"])]
        settings: ModelSettings = kwargs["model_settings"]
        request = {
            **kwargs,
            "input": items,
            "previous_response_id": None,
            "model_settings": replace(settings, extra_body={"provider": OPENROUTER_PROVIDER}),
        }
        response = await super().get_response(*args, **request)
        if response.response_id:
            self._turns[response.response_id] = [*items, *response.to_input_items()]
        return response


def fetch_openrouter_prices(names: set[str]) -> dict[str, Price]:
    response = requests.get(f"{OPENROUTER_URL}/models", headers={"User-Agent": USER_AGENT}, timeout=60)
    response.raise_for_status()
    prices: dict[str, Price] = {}
    for model in response.json()["data"]:
        if model["id"] in names:
            pricing = {key: float(value) * 1_000_000 for key, value in model["pricing"].items() if isinstance(value, str)}
            base = pricing["prompt"]
            prices[model["id"]] = Price(
                base,
                pricing.get("input_cache_read", base),
                pricing.get("input_cache_write", base),
                pricing["completion"],
            )
    if missing := names - prices.keys():
        raise SystemExit(f"OpenRouter does not list {', '.join(sorted(missing))}")
    return prices


def fetch_decision(decision: str, cache: Path) -> tuple[dict[str, Any], DocumentContext]:
    """Return a published record and its judgment text, downloading the PDF once."""
    headers = {"User-Agent": USER_AGENT}
    response = requests.get(RECORD_URL, params={"table": "Court Decisions", "id": decision}, headers=headers, timeout=60)
    response.raise_for_status()
    record: dict[str, Any] = response.json()
    text_file = cache / f"{decision}.md"
    if not text_file.exists():
        pdf = json.loads(record["officialSourcePdf"])[0]
        download = requests.get(f"{STORAGE_URL}{urlparse(pdf['url']).path}", headers=headers, timeout=120)
        download.raise_for_status()
        cache.mkdir(parents=True, exist_ok=True)
        text_file.write_text(extract_text_from_pdf(download.content))
    text = text_file.read_text()
    if len(text) < MIN_TEXT_CHARS:
        raise ValueError(f"{decision} has no extractable text")
    return record, DocumentContext(draft_id=0, text=text, file_name=f"{decision}.pdf")


def _words(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.casefold()))


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


_THEME_ALIASES = {"overriding mandatory rules": "mandatory rules"}
_KNOWN_THEMES = {
    "party autonomy",
    "tacit choice",
    "partial choice",
    "absence of choice",
    "arbitration",
    "freedom of choice",
    "rules of law",
    "dépeçage",
    "public policy",
    "mandatory rules",
    "consumer contracts",
    "employment contracts",
}


def score(task: str, output: dict[str, Any], record: dict[str, Any]) -> float | None:
    """Score an answer against the published record from 0 to 1, or None where only a reader can judge."""
    if task == "jurisdiction_classification":
        return float(output["jurisdiction_code"] == record["jurisdictionsAlpha3Code"])
    if task == "case_citation":
        citation = output["case_citation"]
        return float(not is_placeholder_text(citation) and _words(citation) in _words(record["caseCitation"]))
    if task in {"col_section", "col_retrieval"}:
        passages = [_words(part) for part in re.split(r"\n+", record.get("quote") or "") if len(_words(part)) >= 60]
        extracted = _words(" ".join(output["col_sections"]))
        if not passages:
            return None
        return sum(fuzz.partial_ratio(passage, extracted) >= 85 for passage in passages) / len(passages)
    if task == "themes":
        names = {str(theme["theme"]).casefold() for theme in record["relations"]["themes"]}
        expected = {_THEME_ALIASES.get(name, name) for name in names} & _KNOWN_THEMES
        found = {theme.casefold() for theme in output["themes"]}
        return 2 * len(expected & found) / (len(expected) + len(found)) if expected else None
    if task == "pil_provisions":
        expected_numbers = _numbers(record.get("pilProvisions") or "")
        found_numbers = _numbers(" ".join(output["pil_provisions"]))
        return len(expected_numbers & found_numbers) / len(expected_numbers) if expected_numbers else None
    return None


type TaskCall = Callable[[], Awaitable[Any]]


async def run_task(decision: str, task: str, model: TaskModel, call: TaskCall, record: dict[str, Any]) -> tuple[TaskRun, Any]:
    """Run one task on one model and return its measurements and typed output.

    Some tasks catch API errors and answer with a fallback, so a failed request always fails the run.
    """
    meter = Meter()
    _overrides.set({task: model})
    _meter.set(meter)
    started = time.perf_counter()
    output: Any = None
    run = TaskRun(decision=decision, task=task, model=label(model), seconds=0.0, meter=meter)
    try:
        result = await call()
        output = cast(StepResult[Any], result).output if isinstance(result, StepResult) else result
        run.output = output.model_dump()
        if meter.failures:
            run.error, output = meter.failures[0], None
        else:
            run.score = score(task, run.output, record)
    except Exception as error:  # noqa: BLE001
        run.error = f"{type(error).__name__}: {error}"
    run.seconds = time.perf_counter() - started
    print(f"{decision} {task} {run.model} {run.seconds:.0f}s ${meter.cost:.4f} {run.error or ''}", flush=True)
    return run, output


async def compare_decision(
    decision: str,
    record: dict[str, Any],
    document: DocumentContext,
    candidates: dict[str, list[TaskModel]],
    folder: Path,
) -> list[TaskRun]:
    """Run every task with its configured model and each candidate on the same upstream results."""
    runs: list[TaskRun] = []

    async def step(task: str, call: TaskCall) -> Any:
        models = [get_task_model(task), *(model for model in candidates[task] if model != get_task_model(task))]
        results = await asyncio.gather(
            *(asyncio.create_task(run_task(decision, task, model, call, record)) for model in models)
        )
        runs.extend(run for run, _ in results)
        answer = next((output for _, output in results if output is not None), None)
        if answer is None:
            raise RuntimeError(f"{task} failed on every model")
        return answer

    try:
        jurisdiction_result, sections = await asyncio.gather(
            step("jurisdiction_classification", lambda: detect_precise_jurisdiction_with_confidence(document.text)),
            step("col_section", lambda: extract_col_section(document)),
        )
        system = jurisdiction_result.legal_system_type
        jurisdiction = jurisdiction_result.precise_jurisdiction
        themes, facts, provisions, _, _ = await asyncio.gather(
            step("themes", lambda: classify_themes(document, str(sections), system, jurisdiction)),
            step("relevant_facts", lambda: extract_relevant_facts(document, sections, system, jurisdiction)),
            step("pil_provisions", lambda: extract_pil_provisions(document, sections, system, jurisdiction)),
            step("case_citation", lambda: extract_case_citation(document, system, jurisdiction)),
            step("col_retrieval", lambda: extract_col_section(document)),
        )
        issue = await step("col_issue", lambda: extract_col_issue(document, sections, system, jurisdiction, themes))
        analysis = (document, sections, system, jurisdiction, themes, issue)
        position = await step("courts_position", lambda: extract_courts_position(*analysis))
        obiter = dissent = None
        if requires_common_law_steps(system, jurisdiction):
            obiter, dissent = await asyncio.gather(
                step("obiter_dicta", lambda: extract_obiter_dicta(*analysis)),
                step("dissenting_opinions", lambda: extract_dissenting_opinions(*analysis)),
            )
        await step(
            "abstract",
            lambda: extract_abstract(
                document, system, jurisdiction, themes, facts, provisions, issue, position, obiter, dissent
            ),
        )
    except RuntimeError as error:
        print(f"{decision} stopped: {error}", flush=True)
    write_review(decision, record, runs, folder)
    return runs


def write_review(decision: str, record: dict[str, Any], runs: list[TaskRun], folder: Path) -> None:
    """Write the prose answers in random order without model names, and the key to a separate file."""
    lines = [f"# {decision}: {record['caseCitation']}", ""]
    key: dict[str, dict[str, str]] = {}
    for task, (output_field, record_field) in REVIEWED_TASKS.items():
        answers = [run for run in runs if run.task == task]
        if not answers:
            continue
        random.shuffle(answers)
        lines += [f"## {task}", "", "**Published record**", "", record.get(record_field) or "Not recorded.", ""]
        key[task] = {}
        for letter, run in zip("ABCDEFGH", answers, strict=False):
            key[task][letter] = run.model
            lines += [f"**Answer {letter}**", "", str(run.output.get(output_field) or run.error), ""]
    (folder / "review").mkdir(parents=True, exist_ok=True)
    (folder / "review" / f"{decision}.md").write_text("\n".join(lines))
    (folder / "keys").mkdir(parents=True, exist_ok=True)
    (folder / "keys" / f"{decision}.json").write_text(json.dumps(key, indent=2))


def summarize(runs: list[TaskRun]) -> str:
    """Return a Markdown table with one row per task and model."""
    lines = [
        "| Task | Model | Runs | Failed | Score | Seconds | Cost per run |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for task, model in dict.fromkeys((run.task, run.model) for run in runs):
        group = [run for run in runs if (run.task, run.model) == (task, model)]
        scores = [run.score for run in group if run.score is not None]
        average = f"{sum(scores) / len(scores):.2f} (n={len(scores)})" if scores else "read"
        seconds = sum(run.seconds for run in group) / len(group)
        cost = sum(run.meter.cost for run in group) / len(group)
        failed = sum(run.error is not None for run in group)
        lines.append(f"| {task} | {model} | {len(group)} | {failed} | {average} | {seconds:.1f} | ${cost:.4f} |")
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output", type=Path, required=True, help="folder for results, reviews and downloaded texts")
    parser.add_argument("--decisions", nargs="+", default=list(DEFAULT_DECISIONS), help="CoLD IDs of published decisions")
    for tier, tasks in TIERS.items():
        parser.add_argument(
            f"--{tier}", nargs="+", type=parse_candidate, default=[], metavar="MODEL@EFFORT", help=f"for {', '.join(tasks)}"
        )
    return parser.parse_args()


def openrouter_client(names: set[str]) -> openai.AsyncOpenAI:
    """Load the prices of the OpenRouter models and return a client for them."""
    api_key = ComparisonSettings().OPENROUTER_API_KEY
    if not api_key:
        raise SystemExit("OPENROUTER_API_KEY must be set in backend/.env to compare OpenRouter models")
    PRICES.update(fetch_openrouter_prices(names))
    return openai.AsyncOpenAI(api_key=api_key, base_url=OPENROUTER_URL, timeout=180.0, max_retries=3)


async def compare(decisions: list[str], candidates: dict[str, list[TaskModel]], folder: Path) -> list[TaskRun]:
    """Compare the candidates on several decisions at once and return the runs in decision order.

    Texts are extracted one at a time because PyMuPDF is not thread-safe.
    """
    extraction = asyncio.Lock()
    slots = asyncio.Semaphore(PARALLEL_DECISIONS)

    async def compare_one(decision: str) -> list[TaskRun]:
        async with slots:
            try:
                async with extraction:
                    record, document = await asyncio.to_thread(fetch_decision, decision, folder / "texts")
            except (requests.RequestException, ValueError) as error:
                print(f"{decision} skipped: {error}", flush=True)
                return []
            return await compare_decision(decision, record, document, candidates, folder)

    return [run for runs in await asyncio.gather(*map(compare_one, decisions)) for run in runs]


def main() -> None:
    args = parse_args()
    output: Path = args.output
    candidates: dict[str, list[TaskModel]] = {task: getattr(args, tier) for tier, tasks in TIERS.items() for task in tasks}
    used = {model.name for models in [*candidates.values(), list(TASK_MODELS.values())] for model in models}
    routed = {name for name in used if "/" in name}
    router = openrouter_client(routed) if routed else None
    if unpriced := used - PRICES.keys():
        raise SystemExit(f"Add a price for {', '.join(sorted(unpriced))} to PRICES")

    def build_model(task: str) -> MeteredModel:
        name = task_model(task).name
        if router is not None and name in routed:
            return OpenRouterModel(name, router)
        return MeteredModel(model=name, openai_client=get_openai_client())

    logfire.configure(send_to_logfire=False, console=False)
    set_tracing_disabled(True)
    output.mkdir(parents=True, exist_ok=True)
    with patch.object(agent_factory, "build_model", build_model), patch.object(agent_factory, "get_task_model", task_model):
        runs = asyncio.run(compare(args.decisions, candidates, output))
    (output / "runs.json").write_text(json.dumps([asdict(run) for run in runs], indent=2, ensure_ascii=False))
    summary = summarize(runs)
    (output / "summary.md").write_text(summary + "\n")
    print(f"\n{summary}\n\nTotal cost: ${sum(run.meter.cost for run in runs):.2f}")


if __name__ == "__main__":
    main()
