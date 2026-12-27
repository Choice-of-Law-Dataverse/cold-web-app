"""TypeSafe Jev client for the case analyzer's closed-set classification steps.

Jev is a System One model: it answers typed questions (choice, yes/no) with calibrated
probabilities instead of generating text. Callers ask Jev first and fall back to their
OpenAI agent whenever this returns None or the answer's confidence is below
JEV_MIN_CONFIDENCE. Served through OpenRouter's System One API, which
speaks TypeSafe's protocol: https://docs.typesafe.ai/api
"""

import asyncio
import logging
import random
from collections.abc import Mapping
from typing import Annotated, Any, Literal

import httpx2
import logfire
from pydantic import BaseModel, Field, ValidationError

from app.config import config

logger = logging.getLogger(__name__)

JEV_MIN_CONFIDENCE = 0.8
JEV_STATE_MAX_CHARS = 5000
JEV_REASONING_PREFIX = "Classified by Jev"
MAX_CHOICE_OPTIONS = 255

_SYSTEM_ONE_PATH = "/v1/systemone"
_TIMEOUT_SECONDS = 10.0
_TOTAL_TIMEOUT_SECONDS = 12.0
"""Limit for all attempts together: the OpenAI fallback answers sooner than three slow attempts would."""
_MAX_ERROR_CHARS = 300
_MAX_ATTEMPTS = 3
_RETRY_STATUSES = frozenset({429, 502, 503, 529})
_BACKOFF_BASE_SECONDS = 0.5
_JITTER = random.SystemRandom()
_BACKOFF_MAX_SECONDS = 2.0


class ChoiceAnswer(BaseModel):
    type: Literal["choice"]
    choice: str
    confidence: float
    probabilities: dict[str, float]


class NoulAnswer(BaseModel):
    type: Literal["noul"]
    noul: float = Field(description="Probability of a yes answer, from 0 to 1")


class Usage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    cost: float | None = Field(default=None, description="USD, reported by OpenRouter")


class SystemOneResponse(BaseModel):
    model: str
    answers: dict[str, Annotated[ChoiceAnswer | NoulAnswer, Field(discriminator="type")]]
    usage: Usage = Usage()


def choice_question(instructions: str, criteria: Mapping[str, str | None]) -> dict[str, Any]:
    """A choice question; System One rejects one with more than MAX_CHOICE_OPTIONS options."""
    if len(criteria) > MAX_CHOICE_OPTIONS:
        raise ValueError(f"A Jev choice takes at most {MAX_CHOICE_OPTIONS} options, not {len(criteria)}")
    return {"type": "choice", "instructions": instructions, "criteria": dict(criteria)}


type Entry = str | dict[str, Any] | list[Any]
"""System One accepts plain text or JSON structure for instructions and criteria."""


def noul_question(instructions: Entry, true: Entry | None = None, false: Entry | None = None) -> dict[str, Any]:
    """A yes/no question; OpenRouter rejects criteria unless both outcomes are described."""
    question: dict[str, Any] = {"type": "noul", "instructions": instructions}
    if true is not None and false is not None:
        question["criteria"] = {"true": true, "false": false}
    return question


_client: httpx2.AsyncClient | None = None


def _get_client() -> httpx2.AsyncClient | None:
    """Singleton HTTP client, or None when Jev is not configured."""
    global _client
    if not config.OPENROUTER_API_KEY:
        return None
    if _client is None:
        _client = httpx2.AsyncClient(
            base_url=config.JEV_BASE_URL,
            headers={"Authorization": f"Bearer {config.OPENROUTER_API_KEY}"},
            timeout=_TIMEOUT_SECONDS,
        )
    return _client


async def ask_jev(
    step: str,
    state: str | dict[str, Any],
    questions: Mapping[str, dict[str, Any]],
) -> SystemOneResponse | None:
    """Ask Jev the named questions about state; None when unconfigured or on any failure."""
    client = _get_client()
    if client is None:
        return None
    body = {"state": state, "model": config.JEV_MODEL, "questions": dict(questions)}
    with logfire.span("jev", step=step) as span:
        try:
            async with asyncio.timeout(_TOTAL_TIMEOUT_SECONDS):
                response = await _post_with_retries(client, body)
            response.raise_for_status()
            result = SystemOneResponse.model_validate_json(response.content)
            span.set_attributes(_usage_attributes(result))
            return result
        except httpx2.HTTPStatusError as e:
            logger.warning(
                "Jev %s request failed, falling back to OpenAI: HTTP %d %s",
                step,
                e.response.status_code,
                _error_message(e.response),
            )
            return None
        except (httpx2.HTTPError, ValidationError, TimeoutError) as e:
            logger.warning("Jev %s request failed, falling back to OpenAI: %s: %s", step, type(e).__name__, e)
            return None
        except Exception as e:
            logger.warning("Jev %s request raised %s, falling back to OpenAI: %s", step, type(e).__name__, e, exc_info=True)
            return None


def _error_message(response: httpx2.Response) -> str:
    """The error's own message, shortened; the rest of the body can repeat the decision text that was sent."""
    try:
        body = response.json()
    except ValueError:
        return ""
    error = body.get("error", body.get("detail")) if isinstance(body, dict) else None
    message = error.get("message") if isinstance(error, dict) else error
    return message[:_MAX_ERROR_CHARS] if isinstance(message, str) else ""


async def _post_with_retries(client: httpx2.AsyncClient, body: dict[str, Any]) -> httpx2.Response:
    """POST, retrying timeouts, rate limits and overload with capped exponential backoff, as System One asks."""
    for attempt in range(_MAX_ATTEMPTS - 1):
        try:
            response = await client.post(_SYSTEM_ONE_PATH, json=body)
        except httpx2.TimeoutException:
            await asyncio.sleep(_backoff_seconds(attempt, None))
            continue
        if response.status_code not in _RETRY_STATUSES:
            return response
        await asyncio.sleep(_backoff_seconds(attempt, response.headers.get("Retry-After")))
    return await client.post(_SYSTEM_ONE_PATH, json=body)


def _backoff_seconds(attempt: int, retry_after: str | None) -> float:
    try:
        delay = float(retry_after) if retry_after else _BACKOFF_BASE_SECONDS * 2**attempt
    except ValueError:
        delay = _BACKOFF_BASE_SECONDS * 2**attempt
    return min(delay, _BACKOFF_MAX_SECONDS) + _JITTER.uniform(0, _BACKOFF_BASE_SECONDS / 2)


def _usage_attributes(response: SystemOneResponse) -> dict[str, Any]:
    """GenAI span attributes, so Logfire and pydantic-evals count Jev's tokens and cost like OpenAI's."""
    attributes: dict[str, Any] = {
        "gen_ai.request.model": config.JEV_MODEL,
        "gen_ai.response.model": response.model,
        "gen_ai.usage.input_tokens": response.usage.input_tokens,
        "gen_ai.usage.output_tokens": response.usage.output_tokens,
    }
    if response.usage.cost is not None:
        attributes["operation.cost"] = response.usage.cost
    return attributes


def jev_reasoning(model: str, detail: str) -> str:
    """Reasoning text for an answer Jev gave, recognisable by JEV_REASONING_PREFIX."""
    return f"{JEV_REASONING_PREFIX} ({model}): {detail}"


def confident_choice(response: SystemOneResponse, name: str) -> ChoiceAnswer | None:
    answer = response.answers.get(name)
    if isinstance(answer, ChoiceAnswer) and answer.confidence >= JEV_MIN_CONFIDENCE:
        return answer
    return None


def confidence_level(probability: float) -> Literal["low", "medium", "high"]:
    if probability >= 0.9:
        return "high"
    if probability >= 0.7:
        return "medium"
    return "low"
