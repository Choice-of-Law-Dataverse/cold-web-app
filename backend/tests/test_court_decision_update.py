"""Tests for updating an existing court decision with a case analysis."""

import asyncio
from collections.abc import Callable, Generator, Sequence
from contextlib import contextmanager
from typing import Any

import pytest
import requests
from fastapi import BackgroundTasks, HTTPException
from fastapi.routing import APIRoute

from app.auth import require_editor_or_admin
from app.routes.suggestions import compare_with_court_decision, get_suggestion_detail, router, update_court_decision
from app.schemas.suggestions import CourtDecisionUpdateRequest
from app.services import moderation, suggestion_approval
from app.services.court_decision_update import (
    CourtDecisionChangedError,
    CourtDecisionComparison,
    CourtDecisionNotFoundError,
    CourtDecisionUpdate,
    FieldChange,
)
from app.services.moderation import ModerationService, wake_nocodb
from app.services.moderation_writer import MainDBWriter
from app.services.nocodb import NocoDBService
from app.services.suggestions import SuggestionAlreadyModeratedError, SuggestionNotFoundError

MODERATOR = "editor@cold.global"
COLD_ID = "CD-AUS-12"
RECORD_ID = 1048
VERSION = "2026-01-01 00:00:00+00:00"


class FakeNocoDB:
    """Holds one court decision and records what is sent to it."""

    def __init__(self, **values: Any) -> None:
        self.row: dict[str, Any] = {
            "Id": RECORD_ID,
            "UpdatedAt": VERSION,
            "Case Citation": "Home Ice Cream v McNabb [2018] FCA 1033",
            "Abstract": None,
            "Court's Position": "Curated position.",
            "Internal Notes": "AI Model: gpt-test",
            "Jurisdictions": ["Australia"],
            "Official Source (PDF)": [{"title": "original.pdf"}],
            **values,
        }
        self.updates: list[tuple[int, dict[str, Any]]] = []
        self.links: list[dict[str, Any]] = []
        self.uploads: list[str] = []
        self.jurisdiction_ids = [5]

    def get_row(self, table_id: str, record_id: str, fields: Sequence[str]) -> dict[str, Any]:
        assert record_id == str(RECORD_ID)
        return {field: self.row[field] for field in fields if field in self.row}

    def update_row(self, table_id: str, record_id: int, data: dict[str, Any]) -> dict[str, Any]:
        self.updates.append((record_id, data))
        return {"Id": record_id}

    def create_row(self, table_id: str, data: dict[str, Any]) -> dict[str, Any]:
        raise AssertionError("an update must not create a record")

    def list_jurisdictions(self, name: str) -> list[int]:
        return self.jurisdiction_ids

    def link_records(self, **kwargs: Any) -> None:
        self.links.append(kwargs)

    def upload_file(self, **kwargs: Any) -> None:
        self.uploads.append(kwargs["filename"])


class FakeSuggestions:
    """Holds one case analysis and records the decision made on it."""

    def __init__(self, decided: str | None = None) -> None:
        self.decided = decided
        self.stored: dict[str, Any] = {}
        self.marked: dict[str, Any] | None = None
        self.committed = False

    @contextmanager
    def lock_for_moderation(self, table: str, suggestion_id: int) -> Generator[str]:
        if self.decided is not None:
            raise SuggestionAlreadyModeratedError(self.decided)
        yield "locked-session"
        self.committed = True

    def get_suggestion_by_id(self, table: str, suggestion_id: int, *, session: Any = None) -> dict[str, Any] | None:
        if suggestion_id != 1:
            return None
        return {
            "id": 1,
            "model": "gpt-test",
            "data": {"file_name": "decision.pdf", "pdf_url": "https://blob.example/decision.pdf"},
            "submitted_data": {
                "abstract": "New abstract.",
                "courts_position": "Generated position.",
                "jurisdiction": "Australia",
            },
        }

    def update_payload(self, table: str, suggestion_id: int, payload: dict[str, Any], session: Any) -> None:
        assert session == "locked-session"
        self.stored.update(payload)

    def mark_status(self, table: str, suggestion_id: int, status: str, moderator: str, **kwargs: Any) -> None:
        assert kwargs.pop("session") == "locked-session"
        self.marked = {"status": status, "moderator": moderator, **kwargs}


@pytest.fixture(autouse=True)
def submitted_pdf_content(monkeypatch: pytest.MonkeyPatch) -> None:
    def download(url: str) -> bytes:
        assert url == "https://blob.example/decision.pdf"
        return b"%PDF"

    monkeypatch.setattr(suggestion_approval, "download_blob_with_managed_identity", download)


def _moderation(nocodb: FakeNocoDB, suggestions: FakeSuggestions | None = None) -> ModerationService:
    return ModerationService(
        suggestions or FakeSuggestions(),  # type: ignore[arg-type]
        writer_factory=lambda: MainDBWriter.__new__(MainDBWriter),
        nocodb_factory=lambda: nocodb,  # type: ignore[arg-type, return-value]
        find_record_id=lambda cold_id: RECORD_ID if cold_id == COLD_ID else None,
    )


class TestCompare:
    def test_lists_only_fields_that_would_change(self) -> None:
        nocodb = FakeNocoDB()

        comparison = _moderation(nocodb).compare_with_court_decision(1, COLD_ID)

        assert comparison.version == VERSION
        assert comparison.changes == [
            FieldChange("Abstract", None, "New abstract."),
            FieldChange("Court's Position", "Curated position.", "Generated position."),
        ]
        assert nocodb.updates == []

    def test_internal_notes_are_added_to(self) -> None:
        nocodb = FakeNocoDB(**{"Internal Notes": "Checked by hand."})

        changes = _moderation(nocodb).compare_with_court_decision(1, COLD_ID).changes

        assert FieldChange("Internal Notes", "Checked by hand.", "Checked by hand.\n\nAI Model: gpt-test") in changes

    def test_jurisdiction_and_pdf_are_offered_when_the_record_has_none(self) -> None:
        nocodb = FakeNocoDB(**{"Jurisdictions": [], "Official Source (PDF)": None})

        changes = _moderation(nocodb).compare_with_court_decision(1, COLD_ID).changes

        assert FieldChange("Jurisdictions", None, "Australia") in changes
        assert FieldChange("Official Source (PDF)", None, "decision.pdf") in changes

    def test_refuses_a_record_read_incompletely(self) -> None:
        nocodb = FakeNocoDB()
        del nocodb.row["Abstract"]

        with pytest.raises(RuntimeError, match="did not return Abstract"):
            _moderation(nocodb).compare_with_court_decision(1, COLD_ID)

    def test_unknown_court_decision(self) -> None:
        with pytest.raises(CourtDecisionNotFoundError):
            _moderation(FakeNocoDB()).compare_with_court_decision(1, "CD-AUS-999")

    def test_unknown_suggestion(self) -> None:
        with pytest.raises(SuggestionNotFoundError):
            _moderation(FakeNocoDB()).compare_with_court_decision(404, COLD_ID)


class TestUpdate:
    def test_writes_only_the_chosen_fields_and_approves(self) -> None:
        nocodb = FakeNocoDB()
        suggestions = FakeSuggestions()

        _moderation(nocodb, suggestions).update_court_decision(1, COLD_ID, ["Abstract"], VERSION, MODERATOR)

        assert nocodb.updates == [(RECORD_ID, {"Abstract": "New abstract."})]
        assert (nocodb.links, nocodb.uploads) == ([], [])
        assert suggestions.marked == {
            "status": "approved",
            "moderator": MODERATOR,
            "note": f"Updated existing court decision {COLD_ID}: Abstract",
            "merged_id": RECORD_ID,
        }
        assert suggestions.committed

    def test_keeps_the_values_it_replaces(self) -> None:
        suggestions = FakeSuggestions()

        _moderation(FakeNocoDB(), suggestions).update_court_decision(1, COLD_ID, ["Court's Position"], VERSION, MODERATOR)

        assert suggestions.stored == {
            "updated_court_decision": {
                "cold_id": COLD_ID,
                "previous_values": {"Court's Position": "Curated position."},
            }
        }

    def test_adds_missing_jurisdiction_and_pdf(self) -> None:
        nocodb = FakeNocoDB(**{"Jurisdictions": [], "Official Source (PDF)": None})

        update = _moderation(nocodb).update_court_decision(
            1, COLD_ID, ["Jurisdictions", "Official Source (PDF)"], VERSION, MODERATOR
        )

        assert update.failed_fields == []
        assert nocodb.updates == []
        assert nocodb.links[0]["record_id"] == RECORD_ID
        assert nocodb.links[0]["linked_record_ids"] == [5]
        assert nocodb.uploads == ["decision.pdf"]

    def test_reports_what_could_not_be_added(self) -> None:
        nocodb = FakeNocoDB(Jurisdictions=[])
        nocodb.jurisdiction_ids = []
        suggestions = FakeSuggestions()

        update = _moderation(nocodb, suggestions).update_court_decision(
            1, COLD_ID, ["Abstract", "Jurisdictions"], VERSION, MODERATOR
        )

        assert update.updated_fields == ["Abstract"]
        assert update.failed_fields == ["Jurisdictions"]
        assert suggestions.committed

    def test_records_no_decision_when_nothing_was_written(self) -> None:
        nocodb = FakeNocoDB(Jurisdictions=[])
        nocodb.jurisdiction_ids = []
        suggestions = FakeSuggestions()

        with pytest.raises(RuntimeError, match="Could not write Jurisdictions"):
            _moderation(nocodb, suggestions).update_court_decision(1, COLD_ID, ["Jurisdictions"], VERSION, MODERATOR)

        assert suggestions.marked is None
        assert not suggestions.committed

    @pytest.mark.parametrize(
        ("fields", "version"),
        [(["Abstract"], "2025-12-31 00:00:00+00:00"), (["Abstract", "Case Rank"], VERSION)],
        ids=["record changed since comparison", "field the analysis would not change"],
    )
    def test_refuses_what_the_moderator_did_not_compare(self, fields: list[str], version: str) -> None:
        nocodb = FakeNocoDB()
        suggestions = FakeSuggestions()

        with pytest.raises(CourtDecisionChangedError):
            _moderation(nocodb, suggestions).update_court_decision(1, COLD_ID, fields, version, MODERATOR)

        assert nocodb.updates == []
        assert not suggestions.committed

    def test_refuses_a_decided_suggestion(self) -> None:
        nocodb = FakeNocoDB()

        with pytest.raises(SuggestionAlreadyModeratedError):
            _moderation(nocodb, FakeSuggestions(decided="approved")).update_court_decision(
                1, COLD_ID, ["Abstract"], VERSION, MODERATOR
            )

        assert nocodb.updates == []


class TestOpeningAnAnalysis:
    @pytest.mark.parametrize(
        ("category", "status", "wakes"),
        [
            ("case-analyzer", None, True),
            ("case-analyzer", "completed", True),
            ("case-analyzer", "approved", False),
            ("literature", None, False),
        ],
    )
    def test_starts_nocodb_when_it_may_be_moderated(self, category: str, status: str | None, wakes: bool) -> None:
        class Suggestions:
            def get_suggestion_by_id(self, table: str, suggestion_id: int, **kwargs: Any) -> dict[str, Any]:
                return {"id": suggestion_id, "payload": {}, "moderation_status": status}

        background = BackgroundTasks()
        user = {**EDITOR, "https://cold.global/roles": ["editor"]}

        asyncio.run(get_suggestion_detail(category, 1, background, user, Suggestions()))  # type: ignore[arg-type]

        assert [task.func for task in background.tasks] == ([wake_nocodb] if wakes else [])

    @pytest.mark.parametrize("error", [requests.ConnectionError("unavailable"), ValueError("not configured")])
    def test_an_unavailable_nocodb_is_ignored(self, error: Exception, monkeypatch: pytest.MonkeyPatch) -> None:
        def unavailable() -> NocoDBService:
            raise error

        monkeypatch.setattr(moderation, "nocodb_from_config", unavailable)

        wake_nocodb()


class FakeModeration:
    def __init__(self, error: Exception | None = None, failed_fields: list[str] | None = None) -> None:
        self.error = error
        self.failed_fields = failed_fields or []

    def compare_with_court_decision(self, suggestion_id: int, cold_id: str) -> CourtDecisionComparison:
        if self.error:
            raise self.error
        return CourtDecisionComparison(RECORD_ID, cold_id, "Citation", VERSION, [FieldChange("Abstract", None, "New")])

    def update_court_decision(self, suggestion_id: int, cold_id: str, *args: Any) -> CourtDecisionUpdate:
        if self.error:
            raise self.error
        return CourtDecisionUpdate(RECORD_ID, cold_id, ["Abstract"], {"Abstract": None}, self.failed_fields)


EDITOR = {"https://cold.global/email": MODERATOR}


def _call_compare(moderation: FakeModeration) -> Any:
    return compare_with_court_decision(1, COLD_ID, EDITOR, moderation)  # type: ignore[arg-type]


def _call_update(moderation: FakeModeration) -> Any:
    body = CourtDecisionUpdateRequest(fields=["Abstract"], version=VERSION)
    return update_court_decision(1, COLD_ID, body, EDITOR, moderation)  # type: ignore[arg-type]


class TestRoutes:
    @pytest.mark.parametrize("call", [_call_compare, _call_update])
    @pytest.mark.parametrize(
        ("error", "status_code"),
        [
            (SuggestionNotFoundError("missing"), 404),
            (CourtDecisionNotFoundError(COLD_ID), 404),
            (SuggestionAlreadyModeratedError("approved"), 409),
            (CourtDecisionChangedError(COLD_ID), 409),
            (RuntimeError("boom"), 500),
        ],
    )
    def test_errors_map_to_status_codes(
        self, call: Callable[[FakeModeration], Any], error: Exception, status_code: int
    ) -> None:
        with pytest.raises(HTTPException) as exc:
            call(FakeModeration(error))
        assert exc.value.status_code == status_code

    def test_comparison_is_serialized_in_camel_case(self) -> None:
        assert _call_compare(FakeModeration()).model_dump(by_alias=True) == {
            "coldId": COLD_ID,
            "caseCitation": "Citation",
            "version": VERSION,
            "changes": [{"field": "Abstract", "current": None, "proposed": "New"}],
        }

    def test_partial_update_names_what_is_missing(self) -> None:
        result = _call_update(FakeModeration(failed_fields=["Official Source (PDF)"]))

        assert result.status == "partial"
        assert "Official Source (PDF)" in result.message

    @pytest.mark.parametrize("endpoint", [compare_with_court_decision, update_court_decision])
    def test_requires_a_moderator(self, endpoint: Callable[..., Any]) -> None:
        route = next(r for r in router.routes if isinstance(r, APIRoute) and r.endpoint is endpoint)

        assert require_editor_or_admin in [dependency.call for dependency in route.dependant.dependencies]
