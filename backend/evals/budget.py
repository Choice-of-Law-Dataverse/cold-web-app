"""Model spend tracking for eval runs.

Cost comes from span attributes (`operation.cost`): Logfire's OpenAI Agents instrumentation prices
every OpenAI call, and the Jev client records the cost OpenRouter reports. pydantic-evals sums them
into each finished case's `cost` metric; SpendProcessor adds them to the budget as each call ends, so
the calls of a case that then fails count too. Jev's judging of free-text answers runs in the
evaluators, outside any case, and is added to the budget there, apart from the steps' spend.
"""

from dataclasses import dataclass
from typing import override

import logfire
from agents import set_trace_processors
from opentelemetry.sdk.trace import ReadableSpan, SpanProcessor

from app.config import config

JEV_SPAN_NAME = "jev"
JUDGE_STEP = "eval_judge"


class BudgetExceeded(RuntimeError):
    pass


@dataclass
class Budget:
    """New spend this run: spent by the steps, judge_spent by the judge; max_cost caps their sum."""

    max_cost: float | None = None
    spent: float = 0.0
    judge_spent: float = 0.0
    unpriced_calls: int = 0

    @property
    def total(self) -> float:
        return self.spent + self.judge_spent

    def check(self) -> None:
        if self.max_cost is not None and self.total >= self.max_cost:
            raise BudgetExceeded(f"Spent ${self.total:.2f}, at the ${self.max_cost:.2f} budget; not starting new calls")

    def add_judge_cost(self, cost: float | None) -> None:
        if cost is None:
            self.unpriced_calls += 1
        else:
            self.judge_spent += cost


class SpendProcessor(SpanProcessor):
    """Adds the price of every model call to the budget when the call's span ends, except the judge's."""

    def __init__(self, budget: Budget) -> None:
        self._budget = budget

    @override
    def on_end(self, span: ReadableSpan) -> None:
        attributes = span.attributes or {}
        if "gen_ai.request.model" not in attributes or attributes.get("step") == JUDGE_STEP:
            return
        cost = attributes.get("operation.cost")
        if isinstance(cost, int | float):
            self._budget.spent += cost
        elif attributes.get("gen_ai.operation.name") == "chat":
            self._budget.unpriced_calls += 1


def configure_logfire(budget: Budget) -> None:
    """Instrument like production so model calls are traced and priced; send only if a token is set.

    Logfire's instrumentation does not use the Agents SDK's trace processors, so clearing them stops the SDK from
    exporting eval traces to OpenAI.
    """
    logfire.configure(
        service_name="analyzer-evals",
        token=config.LOGFIRE_TOKEN,
        send_to_logfire="if-token-present",
        console=False,
        additional_span_processors=[SpendProcessor(budget)],
    )
    logfire.instrument_openai_agents()
    set_trace_processors([])
