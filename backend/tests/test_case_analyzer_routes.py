"""Focused route tests for case-analyzer authorization and upload limits."""

import base64
import json
from collections.abc import AsyncGenerator, Callable
from typing import Any
from unittest.mock import MagicMock, patch

import pymupdf
import pytest
from fastapi import HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import ValidationError

from app.auth import EMAIL_CLAIM
from app.routes.case_analyzer import (
    ANALYSIS_FAILED_MESSAGE,
    ANALYSIS_NOT_STARTED_MESSAGE,
    NOT_A_PDF_MESSAGE,
    analyze_document,
    get_draft_for_recovery,
    submit_for_approval,
    upload_document,
)
from app.schemas.case_analyzer import (
    PDF_DATA_URL_PREFIX,
    ConfirmAnalysisRequest,
    DraftRecoveryResponse,
    SubmitForApprovalRequest,
    UploadDocumentRequest,
)
from app.services.case_analysis_store import AnalysisSubmittedError
from app.services.suggestions import SuggestionNotFoundError


def _decode_stream_chunk(chunk: str | bytes | memoryview) -> str:
    if isinstance(chunk, str):
        return chunk
    if isinstance(chunk, memoryview):
        return chunk.tobytes().decode()
    return chunk.decode()


def _make_pdf() -> bytes:
    document = pymupdf.open()
    document.new_page()
    return document.tobytes()


PDF = _make_pdf()


def _pdf_data_url(content: bytes) -> str:
    return f"{PDF_DATA_URL_PREFIX}{base64.b64encode(content).decode()}"


@pytest.mark.asyncio
async def test_analyze_rejects_draft_owned_by_another_user() -> None:
    store = MagicMock()
    store.get.return_value = {
        "id": 7,
        "user_email": "owner@example.com",
        "data": {"pdf_url": "https://storage.example/decision.pdf"},
    }

    with pytest.raises(HTTPException) as exc_info:
        await analyze_document(
            ConfirmAnalysisRequest(draft_id=7, jurisdiction=None, jurisdiction_confirmed=False, resume=False),
            user={EMAIL_CLAIM: "attacker@example.com"},
            store=store,
        )

    assert exc_info.value.status_code == 403
    store.start.assert_not_called()


@pytest.mark.asyncio
async def test_analyze_requires_identifiable_user() -> None:
    store = MagicMock()
    store.get.return_value = {"id": 7, "user_email": "owner@example.com"}

    with pytest.raises(HTTPException) as exc_info:
        await analyze_document(
            ConfirmAnalysisRequest(draft_id=7, jurisdiction=None, jurisdiction_confirmed=False, resume=False),
            user={},
            store=store,
        )

    assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_analyze_fails_closed_when_draft_has_no_owner() -> None:
    store = MagicMock()
    store.get.return_value = {"id": 7, "user_email": None}

    with pytest.raises(HTTPException) as exc_info:
        await analyze_document(
            ConfirmAnalysisRequest(draft_id=7, jurisdiction=None, jurisdiction_confirmed=False, resume=False),
            user={EMAIL_CLAIM: "owner@example.com"},
            store=store,
        )

    assert exc_info.value.status_code == 403


@pytest.mark.asyncio
async def test_upload_rejects_oversized_pdf_before_storage_and_extraction() -> None:
    body = UploadDocumentRequest(file_name="large.pdf", blob_url=_pdf_data_url(b"x" * 11))
    store = MagicMock()

    with (
        patch("app.routes.case_analyzer.upload_blob_with_managed_identity") as upload_blob,
        patch("app.routes.case_analyzer.MAX_PDF_SIZE_BYTES", 10),
        patch("app.routes.case_analyzer.extract_text_from_pdf") as extract_text,
    ):
        response = await upload_document(body, user={EMAIL_CLAIM: "owner@example.com"}, store=store)
        body_chunks = [chunk async for chunk in response.body_iterator]

    response_text = "".join(_decode_stream_chunk(chunk) for chunk in body_chunks)
    assert "PDF file too large" in response_text
    upload_blob.assert_not_called()
    extract_text.assert_not_called()
    store.create_draft.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "blob_url",
    [
        PDF_DATA_URL_PREFIX,
        _pdf_data_url(b"<h1>Decision</h1>"),
        f"{_pdf_data_url(PDF)}!",
        f"{_pdf_data_url(PDF)}é",
    ],
    ids=["empty", "other content", "malformed base64", "non-ASCII text"],
)
async def test_upload_stores_nothing_when_the_content_is_not_a_pdf(blob_url: str) -> None:
    store = MagicMock()

    with patch("app.routes.case_analyzer.upload_blob_with_managed_identity") as upload_blob:
        response = await upload_document(
            UploadDocumentRequest(file_name="decision.pdf", blob_url=blob_url),
            user={EMAIL_CLAIM: "owner@example.com"},
            store=store,
        )
        response_text = "".join([_decode_stream_chunk(chunk) async for chunk in response.body_iterator])

    assert NOT_A_PDF_MESSAGE in response_text
    upload_blob.assert_not_called()
    store.create_draft.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "blob_url",
    [_pdf_data_url(PDF), f"{PDF_DATA_URL_PREFIX}{base64.encodebytes(PDF).decode()}"],
    ids=["one line", "wrapped lines"],
)
async def test_upload_stores_the_sent_pdf_and_saves_its_address(blob_url: str) -> None:
    stored_url = "https://storage.example/case-analysis/decision.pdf"
    store = MagicMock()
    store.create_draft.return_value = 7

    with (
        patch("app.routes.case_analyzer.upload_blob_with_managed_identity", return_value=stored_url) as upload_blob,
        patch("app.routes.case_analyzer.extract_text_from_pdf", return_value="Decision text"),
    ):
        response = await upload_document(
            UploadDocumentRequest(file_name="decision.pdf", blob_url=blob_url),
            user={EMAIL_CLAIM: "owner@example.com"},
            store=store,
        )
        response_text = "".join([_decode_stream_chunk(chunk) async for chunk in response.body_iterator])

    assert "upload_complete" in response_text
    upload_blob.assert_called_once_with(PDF, "decision.pdf")
    assert store.create_draft.call_args.args == ("decision.pdf", stored_url, {EMAIL_CLAIM: "owner@example.com"})


@pytest.mark.parametrize(
    "blob_url",
    [
        "https://storage.example/decision.pdf",
        "https://account.blob.core.windows.net/container/decision.pdf",
        "data:text/html;base64,PGgxPg==",
        " data:application/pdf;base64,JVBERg==",
        "https://storage.example/\ndata:application/pdf;base64,JVBERg==",
        "",
    ],
)
def test_upload_accepts_only_a_pdf_data_url(blob_url: str) -> None:
    with pytest.raises(ValidationError) as exc_info:
        UploadDocumentRequest(file_name="decision.pdf", blob_url=blob_url)

    assert [error["type"] for error in exc_info.value.errors()] == ["string_pattern_mismatch"]


OWNER = {EMAIL_CLAIM: "owner@example.com"}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("owner", "user", "status_code"),
    [
        (None, OWNER, 403),
        ("", OWNER, 403),
        ("owner@example.com", {EMAIL_CLAIM: "attacker@example.com"}, 403),
        ("owner@example.com", {}, 401),
    ],
)
async def test_only_the_recorded_owner_reaches_a_draft(owner: str | None, user: dict[str, Any], status_code: int) -> None:
    store = MagicMock()
    store.get.return_value = {"id": 7, "user_email": owner, "moderation_status": "completed"}

    with pytest.raises(HTTPException) as recovery:
        await get_draft_for_recovery(7, user=user, store=store)
    with pytest.raises(HTTPException) as submission:
        submit_for_approval(SubmitForApprovalRequest(draft_id=7, submitted_data={}), user=user, store=store)

    assert recovery.value.status_code == status_code
    assert submission.value.status_code == status_code
    store.submit.assert_not_called()


@pytest.mark.asyncio
async def test_owner_recovers_and_submits_a_draft_without_stored_error_text() -> None:
    store = MagicMock()
    store.get.return_value = {
        "id": 7,
        "user_email": "owner@example.com",
        "moderation_status": "failed",
        "analyzer": {"error": {"message": "connection to db-internal refused"}, "abstract": {"abstract": "Text"}},
    }

    recovered = await get_draft_for_recovery(7, user=OWNER, store=store)
    submit_for_approval(SubmitForApprovalRequest(draft_id=7, submitted_data={}), user=OWNER, store=store)

    assert isinstance(recovered, DraftRecoveryResponse)
    assert recovered.analyzer_data == {"abstract": {"abstract": "Text"}}
    store.submit.assert_called_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("status", ["pending", "approved", "rejected"])
@pytest.mark.parametrize("resume", [True, False])
async def test_a_submitted_draft_is_not_analyzed_again(status: str, resume: bool) -> None:
    store = MagicMock()
    store.get.return_value = {
        "id": 7,
        "user_email": "owner@example.com",
        "moderation_status": status,
        "data": {"pdf_url": "https://storage.example/decision.pdf"},
    }

    store.submit.side_effect = AnalysisSubmittedError(status)
    request = ConfirmAnalysisRequest(draft_id=7, jurisdiction=None, jurisdiction_confirmed=False, resume=resume)
    analysis = await analyze_document(request, user=OWNER, store=store)
    recovery = await get_draft_for_recovery(7, user=OWNER, store=store)
    submission = submit_for_approval(SubmitForApprovalRequest(draft_id=7, submitted_data={}), user=OWNER, store=store)

    for response in (analysis, recovery, submission):
        assert isinstance(response, JSONResponse)
        assert response.status_code == 400
        body = json.loads(bytes(response.body))
        assert body["code"] == "draft_submitted"
        assert status in body["detail"]
    store.start.assert_not_called()


@pytest.mark.asyncio
async def test_a_draft_submitted_while_its_document_loads_is_not_analyzed() -> None:
    store = MagicMock()
    store.get.return_value = {
        "id": 7,
        "user_email": "owner@example.com",
        "moderation_status": "completed",
        "data": {"pdf_url": "https://storage.example/decision.pdf"},
    }
    store.start.side_effect = AnalysisSubmittedError("pending")

    with (
        patch("app.routes.case_analyzer.analyze_case_streaming") as analysis,
        patch("app.routes.case_analyzer.get_text_from_blob", return_value="Decision text"),
    ):
        response = await analyze_document(
            ConfirmAnalysisRequest(draft_id=7, jurisdiction=None, jurisdiction_confirmed=False, resume=False),
            user=OWNER,
            store=store,
        )
        assert isinstance(response, StreamingResponse)
        body = "".join([_decode_stream_chunk(chunk) async for chunk in response.body_iterator])

    assert "already submitted" in body
    assert _events(body)[-1]["code"] == "draft_submitted"
    analysis.assert_not_called()


@pytest.mark.asyncio
async def test_failed_analysis_hides_the_internal_error() -> None:
    async def failing_analysis(*_args: Any, **_kwargs: Any) -> AsyncGenerator[dict[str, Any]]:
        raise RuntimeError("connection to db-internal refused")
        yield {}

    store = MagicMock()
    store.get.return_value = {
        "id": 7,
        "user_email": "owner@example.com",
        "data": {"full_text": "Decision text", "pdf_url": "https://storage.example/decision.pdf"},
    }
    with (
        patch("app.routes.case_analyzer.analyze_case_streaming", failing_analysis),
        patch("app.routes.case_analyzer.get_text_from_blob", return_value="Decision text"),
    ):
        response = await analyze_document(
            ConfirmAnalysisRequest(draft_id=7, jurisdiction=None, jurisdiction_confirmed=False, resume=False),
            user=OWNER,
            store=store,
        )
        assert isinstance(response, StreamingResponse)
        body = "".join([_decode_stream_chunk(chunk) async for chunk in response.body_iterator])

    assert ANALYSIS_FAILED_MESSAGE in body
    assert "db-internal" not in body
    assert "db-internal" not in str(store.fail.call_args_list)


@pytest.mark.asyncio
async def test_submitting_a_draft_stops_its_running_analysis() -> None:
    closed = False

    async def analysis(*_args: Any, **_kwargs: Any) -> AsyncGenerator[dict[str, Any]]:
        nonlocal closed
        try:
            yield {"step": "abstract", "status": "completed", "data": {"abstract": "Late result"}}
            yield {"step": "analysis_complete", "status": "completed", "data": {"done": True}}
        finally:
            closed = True

    store = MagicMock()
    store.get.return_value = {
        "id": 7,
        "user_email": "owner@example.com",
        "data": {"pdf_url": "https://storage.example/decision.pdf"},
    }
    store.save_step.side_effect = AnalysisSubmittedError("pending")
    with (
        patch("app.routes.case_analyzer.analyze_case_streaming", analysis),
        patch("app.routes.case_analyzer.get_text_from_blob", return_value="Decision text"),
    ):
        response = await analyze_document(
            ConfirmAnalysisRequest(draft_id=7, jurisdiction=None, jurisdiction_confirmed=False, resume=False),
            user=OWNER,
            store=store,
        )
        assert isinstance(response, StreamingResponse)
        body = "".join([_decode_stream_chunk(chunk) async for chunk in response.body_iterator])

    assert "already submitted" in body
    assert "Late result" not in body
    assert closed
    store.save_step.assert_called_once()
    store.complete.assert_not_called()
    store.fail.assert_not_called()


async def _analyze_stored_draft(store: MagicMock, analysis: Callable[..., Any], *, resume: bool = False) -> str:
    store.get.return_value = {
        "id": 7,
        "user_email": "owner@example.com",
        "data": {"pdf_url": "https://storage.example/decision.pdf"},
    }
    with (
        patch("app.routes.case_analyzer.analyze_case_streaming", analysis),
        patch("app.routes.case_analyzer.get_text_from_blob", return_value="Decision text"),
    ):
        response = await analyze_document(
            ConfirmAnalysisRequest(draft_id=7, jurisdiction=None, jurisdiction_confirmed=False, resume=resume),
            user=OWNER,
            store=store,
        )
        assert isinstance(response, StreamingResponse)
        return "".join([_decode_stream_chunk(chunk) async for chunk in response.body_iterator])


@pytest.mark.asyncio
@pytest.mark.parametrize("resume", [True, False])
@pytest.mark.parametrize(
    ("error", "message"),
    [
        (SuggestionNotFoundError("Case analysis 7 not found"), "Draft not found"),
        (RuntimeError("connection to db-internal refused"), ANALYSIS_NOT_STARTED_MESSAGE),
    ],
    ids=["deleted draft", "database failure"],
)
async def test_an_analysis_that_cannot_be_recorded_does_not_run(error: Exception, message: str, resume: bool) -> None:
    store = MagicMock()
    store.start.side_effect = error
    analysis = MagicMock()

    body = await _analyze_stored_draft(store, analysis, resume=resume)

    assert message in body
    assert _events(body)[-1]["code"] == (
        "draft_not_found" if isinstance(error, SuggestionNotFoundError) else "analysis_not_started"
    )
    assert "db-internal" not in body
    analysis.assert_not_called()
    store.save_step.assert_not_called()
    store.fail.assert_not_called()


async def _finished_analysis(*_args: Any, **_kwargs: Any) -> AsyncGenerator[dict[str, Any]]:
    yield {"step": "analysis_complete", "status": "completed"}


async def _analysis_with_failed_step(*_args: Any, **_kwargs: Any) -> AsyncGenerator[dict[str, Any]]:
    yield {"step": "col_extraction", "status": "error", "error": "Step failed"}


async def _analysis_with_completed_step(*_args: Any, **_kwargs: Any) -> AsyncGenerator[dict[str, Any]]:
    yield {"step": "col_extraction", "status": "completed", "data": {"col_sections": ["Text"]}}
    yield {"step": "analysis_complete", "status": "completed"}


async def _crashed_analysis(*_args: Any, **_kwargs: Any) -> AsyncGenerator[dict[str, Any]]:
    raise RuntimeError("model unavailable")
    yield {}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "analysis", [_finished_analysis, _analysis_with_completed_step, _analysis_with_failed_step, _crashed_analysis]
)
@pytest.mark.parametrize(
    ("error", "code", "message"),
    [
        (AnalysisSubmittedError("pending"), "draft_submitted", "already submitted"),
        (SuggestionNotFoundError("Case analysis 7 not found"), "draft_not_found", "Draft not found"),
    ],
    ids=["submitted", "deleted"],
)
async def test_an_author_learns_that_the_draft_was_submitted_or_deleted_during_its_run(
    error: Exception, code: str, message: str, analysis: Callable[..., Any]
) -> None:
    store = MagicMock()
    store.save_step.side_effect = error
    store.complete.side_effect = error
    store.fail.side_effect = error

    body = await _analyze_stored_draft(store, analysis)

    events = _events(body)
    assert [event["step"] for event in events] == ["initializing", "error"]
    assert message in events[-1]["error"]
    assert events[-1]["code"] == code


def _events(body: str) -> list[dict[str, Any]]:
    return [json.loads(line.removeprefix("data: ")) for line in body.splitlines() if line.startswith("data: ")]


@pytest.mark.asyncio
async def test_completion_is_sent_once_after_the_draft_is_saved() -> None:
    store = MagicMock()
    events = _events(await _analyze_stored_draft(store, _finished_analysis))

    assert [event["step"] for event in events] == ["initializing", "analysis_complete"]
    assert events[-1]["data"] == {"done": True}
    store.complete.assert_called_once_with(7)
    store.save_step.assert_not_called()


@pytest.mark.asyncio
async def test_a_failed_step_is_reported_after_recording_the_failure() -> None:
    store = MagicMock()
    events = _events(await _analyze_stored_draft(store, _analysis_with_failed_step))

    assert events[-1] == {"step": "col_extraction", "status": "error", "error": "Step failed"}
    store.fail.assert_called_once_with(7)
    store.complete.assert_not_called()


@pytest.mark.asyncio
async def test_a_citation_error_does_not_end_the_run() -> None:
    async def analysis(*_args: Any, **_kwargs: Any) -> AsyncGenerator[dict[str, Any]]:
        yield {"step": "case_citation", "status": "error", "error": "No citation"}
        yield {"step": "analysis_complete", "status": "completed"}

    store = MagicMock()
    events = _events(await _analyze_stored_draft(store, analysis))

    assert [event["step"] for event in events] == ["initializing", "case_citation", "analysis_complete"]
    assert events[1]["terminal"] is False
    store.complete.assert_called_once_with(7)
    store.fail.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["save_step", "complete"])
async def test_a_failed_write_never_reports_unsaved_progress(failure: str) -> None:
    async def analysis(*_args: Any, **_kwargs: Any) -> AsyncGenerator[dict[str, Any]]:
        yield {"step": "col_extraction", "status": "completed", "data": {"col_sections": ["Text"]}}
        yield {"step": "abstract", "status": "completed", "data": {"abstract": "Summary"}}
        yield {"step": "analysis_complete", "status": "completed"}

    store = MagicMock()
    error = RuntimeError("connection to db-internal refused")
    if failure == "save_step":
        store.save_step.side_effect = [None, error]
    else:
        store.complete.side_effect = error

    events = _events(await _analyze_stored_draft(store, analysis))

    saved = ["col_extraction"] if failure == "save_step" else ["col_extraction", "abstract"]
    assert [event["step"] for event in events] == ["initializing", *saved, "error"]
    assert events[-1]["error"] == ANALYSIS_FAILED_MESSAGE
    store.fail.assert_called_once()
    if failure == "save_step":
        store.complete.assert_not_called()
