"""Tests for case-analysis model routing."""

import pytest

from app.case_analyzer.config import TASK_MODELS, TaskModel, get_task_model


@pytest.mark.parametrize("task", ["col_issue", "col_section", "courts_position", "dissenting_opinions", "obiter_dicta"])
def test_legal_analysis_reasons_on_the_strongest_tier(task: str) -> None:
    assert get_task_model(task) == TaskModel("gpt-5.6-terra", "medium")


@pytest.mark.parametrize("task", ["abstract", "relevant_facts"])
def test_writing_tasks_run_without_reasoning(task: str) -> None:
    assert get_task_model(task) == TaskModel("gpt-5.4-mini", "none")


@pytest.mark.parametrize(
    "task",
    ["case_citation", "col_retrieval", "jurisdiction_classification", "legal_system", "pil_provisions", "themes", "unknown"],
)
def test_extraction_and_unknown_tasks_run_on_the_cheapest_tier(task: str) -> None:
    assert get_task_model(task) == TaskModel("gpt-5.4-nano", "none")


def test_every_task_sets_its_reasoning_effort() -> None:
    assert all(model.effort is not None for model in TASK_MODELS.values())
