"""Construction of the agents that run case analysis tasks."""

from collections.abc import Sequence
from typing import Any

from agents import Agent, ModelSettings, Tool
from agents.models.interface import Model
from agents.models.openai_responses import OpenAIResponsesModel
from openai.types.shared import Reasoning

from .config import get_openai_client, get_task_model


def build_model(task: str) -> Model:
    """Return the model client a task runs on."""
    return OpenAIResponsesModel(model=get_task_model(task).name, openai_client=get_openai_client())


def build_agent(
    task: str,
    *,
    name: str,
    instructions: str,
    output_type: type[Any] | None = None,
    tools: Sequence[Tool] = (),
) -> Agent[Any]:
    """Build the agent for a task with the model and reasoning effort configured for it."""
    return Agent[Any](
        name=name,
        instructions=instructions,
        output_type=output_type,
        tools=list(tools),
        model=build_model(task),
        model_settings=ModelSettings(reasoning=Reasoning(effort=get_task_model(task).effort)),
    )
