"""Tests for case-analysis model routing."""

import pytest

from app.case_analyzer.config import TASK_MODELS, TaskModel, get_task_model


@pytest.mark.parametrize(
    "task", ["col_issue", "col_section_fallback", "courts_position", "dissenting_opinions", "obiter_dicta"]
)
def test_legal_analysis_reasons_on_the_strongest_tier(task: str) -> None:
    assert get_task_model(task) == TaskModel("gpt-6.2-sol", "medium")


@pytest.mark.parametrize("task", ["abstract", "col_section", "relevant_facts"])
def test_writing_and_candidate_audit_run_without_reasoning(task: str) -> None:
    assert get_task_model(task) == TaskModel("gpt-6.1-terra", "none")


@pytest.mark.parametrize(
    "task",
    ["case_citation", "col_retrieval", "jurisdiction_classification", "legal_system", "pil_provisions", "themes", "unknown"],
)
def test_extraction_and_unknown_tasks_run_on_the_cheapest_tier(task: str) -> None:
    assert get_task_model(task) == TaskModel("gpt-6-luna", "low")


def test_every_task_sets_its_reasoning_effort() -> None:
    assert all(model.effort is not None for model in TASK_MODELS.values())
