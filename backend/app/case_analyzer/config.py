"""Configuration for case analysis service."""

import logging
from dataclasses import dataclass

import openai
from agents import set_tracing_export_api_key
from openai.types.shared import ReasoningEffort

from app.config import config

logger = logging.getLogger(__name__)

_openai_client: openai.AsyncOpenAI | None = None
_tracing_configured = False


def get_openai_client() -> openai.AsyncOpenAI:
    """Get singleton AsyncOpenAI client for agents."""
    global _openai_client, _tracing_configured
    if not _tracing_configured:
        set_tracing_export_api_key(config.OPENAI_API_KEY or "")
        _tracing_configured = True
    if _openai_client is None:
        _openai_client = openai.AsyncOpenAI(
            api_key=config.OPENAI_API_KEY,
            timeout=60.0,
            max_retries=3,
        )
    return _openai_client


@dataclass(frozen=True)
class TaskModel:
    """The model a task runs on and its reasoning effort.

    The effort is always explicit because API defaults differ between model generations.
    """

    name: str
    effort: ReasoningEffort


_EXTRACTION = TaskModel("gpt-6-luna", "low")
_WRITING = TaskModel("gpt-6.1-terra", "none")
_CANDIDATE_AUDIT = TaskModel("gpt-6.1-terra", "none")
_LEGAL_ANALYSIS = TaskModel("gpt-6.2-sol", "medium")

TASK_MODELS: dict[str, TaskModel] = {
    "abstract": _WRITING,
    "case_citation": _EXTRACTION,
    "col_issue": _LEGAL_ANALYSIS,
    "col_retrieval": _EXTRACTION,
    "col_section": _CANDIDATE_AUDIT,
    "col_section_fallback": _LEGAL_ANALYSIS,
    "courts_position": _LEGAL_ANALYSIS,
    "dissenting_opinions": _LEGAL_ANALYSIS,
    "jurisdiction_classification": _EXTRACTION,
    "legal_system": _EXTRACTION,
    "obiter_dicta": _LEGAL_ANALYSIS,
    "pil_provisions": _EXTRACTION,
    "relevant_facts": _WRITING,
    "themes": _EXTRACTION,
}


def get_task_model(task: str) -> TaskModel:
    """Return the model and reasoning effort for a task, or the extraction tier for an unknown one."""
    return TASK_MODELS.get(task, _EXTRACTION)
