import asyncio
import base64
import json
import logging
from collections.abc import AsyncGenerator
from typing import Any

import logfire
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.auth import extract_user_identity, require_user, verify_frontend_request
from app.case_analyzer import (
    JurisdictionOutput,
    analyze_case_streaming,
    extract_text_from_pdf,
)
from app.case_analyzer.resume import ANALYSIS_STEP_KEYS, jurisdiction_from_analyzer_data, load_cached_results
from app.case_analyzer.steps import AnalysisStep, persisted_key
from app.case_analyzer.utils.pdf_handler import is_pdf
from app.schemas.case_analyzer import (
    PDF_DATA_URL_PREFIX,
    ConfirmAnalysisRequest,
    DraftRecoveryResponse,
    JurisdictionInfo,
    SubmitForApprovalRequest,
    SubmitForApprovalResponse,
    UploadDocumentRequest,
    UserAnalysisSummary,
)
from app.services.azure_storage import (
    get_text_from_blob,
    upload_blob_with_managed_identity,
)
from app.services.suggestions import (
    SUBMITTED_STATUSES,
    AnalysisSubmittedError,
    PendingDecisionUpdateError,
    SuggestionAlreadyModeratedError,
    SuggestionService,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/case-analyzer", tags=["Case Analyzer"], dependencies=[Depends(verify_frontend_request)])

MAX_PDF_SIZE_BYTES = 50 * 1024 * 1024

NOT_A_PDF_MESSAGE = "The file is not a valid PDF. Please choose another file."

ANALYSIS_FAILED_MESSAGE = "The analysis failed. Please try again."


def _require_draft_owner(record: dict[str, Any], user: dict[str, Any], draft_id: int, action: str) -> None:
    """Refuse a draft to anyone but its recorded owner; a draft without an owner is refused to everyone.

    Raises:
        HTTPException: 401 when the token names no user, 403 when the user does not own the draft.
    """
    identity = extract_user_identity(user)
    if not identity:
        raise HTTPException(status_code=401, detail="Unable to identify user")
    owner = record.get("user_email")
    if not isinstance(owner, str) or identity != owner:
        logger.warning("User %s attempted to %s draft %d owned by %s", identity, action, draft_id, owner)
        raise HTTPException(status_code=403, detail=f"You can only {action} your own drafts")


def _decode_pdf_data_url(data_url: str) -> bytes:
    """Return the content of a PDF data URL, empty when its base64 is malformed; line breaks in it are allowed."""
    try:
        return base64.b64decode("".join(data_url.removeprefix(PDF_DATA_URL_PREFIX).split()), validate=True)
    except ValueError:
        return b""


def get_suggestion_service() -> SuggestionService:
    return SuggestionService()


@router.post(
    "/upload",
    summary="Upload a court decision PDF for initial processing",
    description=(
        "Upload a PDF court decision as a base64-encoded data URL. The system will:\n\n"
        "1. **Upload to storage** — decode and persist the PDF in Azure Blob Storage\n"
        "2. **Validate text extraction** — confirm the PDF parses to machine-readable text\n"
        "3. **Save draft** — persist the draft in the database for subsequent analysis\n\n"
        "Returns a **Server-Sent Events (SSE)** stream with progress updates and periodic heartbeats. "
        "The final event contains the `draft_id`. Jurisdiction detection runs during `/analyze` in "
        "parallel with the choice-of-law section extraction. "
        "Maximum PDF size: 50 MB. Requires authentication."
    ),
    responses={
        200: {
            "description": "SSE stream of processing steps. Final event includes `draft_id`.",
            "content": {"text/event-stream": {}},
        },
    },
)
async def upload_document(
    body: UploadDocumentRequest,
    request: Request,
    user: dict[str, Any] = Depends(require_user),
    service: SuggestionService = Depends(get_suggestion_service),
) -> StreamingResponse:
    file_name = body.file_name
    blob_url = body.blob_url

    async def event_generator() -> AsyncGenerator[str]:
        with logfire.span("upload_document", file_name=file_name, blob_url=blob_url[:100]):
            # Yield immediately so the client knows the stream is connected
            init_event = json.dumps({"step": "initializing", "status": "in_progress"})
            yield f"data: {init_event}\n\n"

            # Step 1: Upload to storage
            yield f"data: {json.dumps({'step': 'uploading_to_storage', 'status': 'in_progress'})}\n\n"

            try:
                pdf_bytes = _decode_pdf_data_url(blob_url)

                if len(pdf_bytes) > MAX_PDF_SIZE_BYTES:
                    error_event = json.dumps(
                        {
                            "step": "error",
                            "status": "error",
                            "error": f"PDF file too large ({len(pdf_bytes) / 1024 / 1024:.1f}MB). Maximum size is {MAX_PDF_SIZE_BYTES / 1024 / 1024}MB",
                        }
                    )
                    yield f"data: {error_event}\n\n"
                    return

                if not await asyncio.to_thread(is_pdf, pdf_bytes):
                    error_event = json.dumps({"step": "error", "status": "error", "error": NOT_A_PDF_MESSAGE})
                    yield f"data: {error_event}\n\n"
                    return

                try:
                    # Run blocking I/O in thread pool
                    azure_blob_url = await asyncio.to_thread(upload_blob_with_managed_identity, pdf_bytes, file_name)
                except Exception as upload_error:
                    logger.exception("Failed to upload PDF to Azure: %s", str(upload_error))
                    error_event = json.dumps(
                        {
                            "step": "error",
                            "status": "error",
                            "error": "Failed to upload PDF to storage. Please try again or contact support.",
                        }
                    )
                    yield f"data: {error_event}\n\n"
                    return
            except Exception as e:
                logger.exception("Failed to get PDF content: %s", str(e))
                error_event = json.dumps({"step": "error", "status": "error", "error": "Failed to get PDF content"})
                yield f"data: {error_event}\n\n"
                return

            yield f"data: {json.dumps({'step': 'uploading_to_storage', 'status': 'completed'})}\n\n"

            # Step 2: Validate PDF text extraction (the bytes were already in blob; we re-extract on /analyze)
            yield f"data: {json.dumps({'step': 'extracting_text', 'status': 'in_progress'})}\n\n"

            try:
                await asyncio.to_thread(extract_text_from_pdf, pdf_bytes, [0])
            except Exception:
                logger.exception("Failed to extract text from PDF file=%s", file_name)
                error_event = json.dumps(
                    {
                        "step": "error",
                        "status": "error",
                        "error": "Failed to extract text from PDF",
                    }
                )
                yield f"data: {error_event}\n\n"
                return

            yield f"data: {json.dumps({'step': 'extracting_text', 'status': 'completed'})}\n\n"

            # Step 3: Save draft (jurisdiction detection now runs in parallel with col_extraction during /analyze)
            yield f"data: {json.dumps({'step': 'saving_draft', 'status': 'in_progress'})}\n\n"

            draft_payload = {
                "file_name": file_name,
                "pdf_url": azure_blob_url,
                "moderation_status": "draft",
            }

            try:
                # Run blocking DB calls in thread pool
                client_ip = request.client.host if request.client else None
                user_agent = request.headers.get("User-Agent")
                draft_id = await asyncio.to_thread(
                    service.save_suggestion,
                    payload=draft_payload,
                    table="case_analyzer",
                    client_ip=client_ip,
                    user_agent=user_agent,
                    source="case_analyzer_workflow",
                    user=user,
                )
            except Exception as e:
                logger.exception("Failed to save draft to database: %s", str(e))
                error_event = json.dumps(
                    {
                        "step": "error",
                        "status": "error",
                        "error": "Failed to save draft to database",
                    }
                )
                yield f"data: {error_event}\n\n"
                return

            yield f"data: {json.dumps({'step': 'saving_draft', 'status': 'completed'})}\n\n"

            # Final: Upload complete with all data
            complete_event = json.dumps(
                {
                    "step": "upload_complete",
                    "status": "completed",
                    "data": {"draft_id": draft_id},
                }
            )
            yield f"data: {complete_event}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@router.post(
    "/analyze",
    summary="Run full AI-powered case analysis",
    description=(
        "Trigger the full analysis workflow on an uploaded draft. The system runs multiple "
        "LLM-powered extraction steps; jurisdiction detection and choice-of-law section "
        "extraction run concurrently as stage 1, then the dependent steps fan out:\n\n"
        "- **Jurisdiction detection** (parallel with col_section, unless `jurisdiction` is "
        "provided in the body as a user override from the Review & Submit screen)\n"
        "- **Choice-of-law section** extraction\n"
        "- **Theme** classification\n"
        "- **Case citation** extraction\n"
        "- **Relevant facts** extraction\n"
        "- **PIL provisions** extraction\n"
        "- **Choice-of-law issue** extraction\n"
        "- **Court's position** extraction\n"
        "- **Obiter dicta** and **dissenting opinions** (common-law and Indian decisions only)\n"
        "- **Abstract** generation\n\n"
        "Returns a **Server-Sent Events (SSE)** stream with each step's result as it completes. "
        "The draft is updated in the database after each step for crash recovery. "
        "Set `resume=true` to skip already-completed steps (e.g. after a network interruption). "
        "A draft that was submitted for moderation cannot be analyzed again. "
        "Requires authentication."
    ),
    responses={
        200: {
            "description": "SSE stream of analysis steps. Final event has `analysis_complete` status.",
            "content": {"text/event-stream": {}},
        },
        400: {"description": "Draft already submitted for moderation."},
    },
)
async def analyze_document(
    body: ConfirmAnalysisRequest,
    user: dict[str, Any] = Depends(require_user),
    service: SuggestionService = Depends(get_suggestion_service),
) -> StreamingResponse:
    draft_id = body.draft_id
    record = service.get_case_analyzer_full(draft_id)
    if not record:
        logger.error("Draft not found: %d", draft_id)
        raise HTTPException(status_code=404, detail="Draft not found")

    _require_draft_owner(record, user, draft_id, "analyze")

    current_status = record.get("moderation_status")
    if current_status in SUBMITTED_STATUSES:
        raise HTTPException(status_code=400, detail=str(AnalysisSubmittedError(current_status)))

    jurisdiction_override: JurisdictionOutput | None = None
    if body.jurisdiction is not None:
        jurisdiction_override = JurisdictionOutput.model_validate(body.jurisdiction.model_dump())

    async def event_generator() -> AsyncGenerator[str]:
        HEARTBEAT_INTERVAL_SECONDS = 15
        step_name: str | None = None
        next_task: asyncio.Task[dict[str, Any]] | None = None

        with logfire.span("analyze_document", draft_id=draft_id):
            # Yield immediately so the client knows the stream is connected
            init_event = json.dumps({"step": "initializing", "status": "in_progress"})
            yield f"data: {init_event}\n\n"

            # Get full text from Azure blob storage
            legacy_data = record.get("data", {})
            pdf_url = legacy_data.get("pdf_url")
            file_name = legacy_data.get("file_name")
            if not pdf_url:
                logger.error("No pdf_url found for draft: %d", draft_id)
                error_event = json.dumps(
                    {
                        "step": "error",
                        "status": "error",
                        "error": "No document available for analysis. Please upload the document again.",
                    }
                )
                yield f"data: {error_event}\n\n"
                return

            try:
                text = await asyncio.to_thread(get_text_from_blob, pdf_url)
            except Exception as e:
                logger.exception("Failed to extract text from PDF blob: %s", str(e))
                error_event = json.dumps(
                    {
                        "step": "error",
                        "status": "error",
                        "error": "Failed to retrieve document from storage. The document may have been deleted. Please upload the document again.",
                    }
                )
                yield f"data: {error_event}\n\n"
                return

            nonlocal jurisdiction_override
            cached_results: dict[str, Any] | None = None
            try:
                if body.resume:
                    analyzer_data = service.get_analyzer_data(draft_id) or {}
                    cached_results = load_cached_results(analyzer_data)
                    if jurisdiction_override is None:
                        jurisdiction_override = jurisdiction_from_analyzer_data(analyzer_data)
            except Exception as e:
                logger.exception("Failed to fetch cached results for resume: %s", str(e))

            try:
                service.update_moderation_status(draft_id, "analyzing")

                if not body.resume:
                    service.clear_analyzer_steps(draft_id, ANALYSIS_STEP_KEYS)

                if body.jurisdiction is not None and jurisdiction_override is not None:
                    service.update_analyzer_step(
                        draft_id,
                        "jurisdiction",
                        {**jurisdiction_override.model_dump(), "user_confirmed": body.jurisdiction_confirmed},
                    )
            except AnalysisSubmittedError as e:
                yield f"data: {json.dumps({'step': 'error', 'status': 'error', 'error': str(e)})}\n\n"
                return
            except Exception as e:
                logger.exception("Failed to prepare draft state in database: %s", str(e))

            with logfire.span(
                "case_analysis_stream",
                resume=body.resume,
                draft_id=draft_id,
            ):
                try:
                    async_gen = analyze_case_streaming(
                        text,
                        cached_results,
                        draft_id=draft_id,
                        jurisdiction_override=jurisdiction_override,
                        file_name=file_name if isinstance(file_name, str) else None,
                    )
                    generator_exhausted = False
                    analysis_completed = False

                    while not generator_exhausted:
                        # Create task for getting next item from generator
                        next_task = asyncio.create_task(async_gen.__anext__())

                        # Wait for task with periodic heartbeats
                        while True:
                            done, _ = await asyncio.wait(
                                {next_task},
                                timeout=HEARTBEAT_INTERVAL_SECONDS,
                            )

                            if done:
                                # Task completed - get result (may raise StopAsyncIteration)
                                try:
                                    result = next_task.result()
                                except StopAsyncIteration:
                                    # Generator exhausted - exit outer loop
                                    next_task = None
                                    generator_exhausted = True
                                    break

                                next_task = None
                                step_name = result.get("step")

                                if step_name == AnalysisStep.ANALYSIS_COMPLETE:
                                    analysis_completed = True

                                if result.get("status") == "completed" and result.get("data"):
                                    if step_name:
                                        persist_key = persisted_key(step_name)
                                        try:
                                            step_payload = result.get("data")
                                            if step_payload and isinstance(step_payload, dict):
                                                with logfire.span(
                                                    "persist_case_analyzer_step",
                                                    step=persist_key,
                                                    draft_id=draft_id,
                                                ):
                                                    service.update_analyzer_step(draft_id, persist_key, step_payload)
                                        except Exception as e:
                                            logger.exception("Failed to update step %s in database: %s", step_name, str(e))

                                event_data = json.dumps(result)
                                yield f"data: {event_data}\n\n"
                                break  # Exit inner loop, get next item
                            else:
                                # Timeout - send heartbeat to keep connection alive
                                yield 'data: {"step": "heartbeat", "status": "in_progress"}\n\n'

                    if analysis_completed:
                        try:
                            with logfire.span("finalize_case_analyzer_draft", draft_id=draft_id):
                                service.update_moderation_status(draft_id, "completed")
                        except Exception as e:
                            logger.exception("Failed to mark draft as completed: %s", str(e))

                        done_payload = {
                            "step": AnalysisStep.ANALYSIS_COMPLETE,
                            "status": "completed",
                            "data": {"done": True},
                        }
                        yield f"data: {json.dumps(done_payload)}\n\n"
                    else:
                        try:
                            with logfire.span("fail_case_analyzer_draft", draft_id=draft_id):
                                service.update_moderation_status(draft_id, "failed")
                        except Exception as e:
                            logger.exception("Failed to mark draft as failed: %s", str(e))

                except asyncio.CancelledError:
                    # Client disconnected - clean up gracefully
                    logger.info("Analysis stream cancelled for draft %d (client disconnected)", draft_id)
                    if next_task and not next_task.done():
                        next_task.cancel()
                    raise

                except Exception as e:
                    logger.exception("Analysis workflow failed: %s", str(e))

                    if next_task and not next_task.done():
                        next_task.cancel()

                    try:
                        with logfire.span("fail_case_analyzer_draft", draft_id=draft_id):
                            service.update_moderation_status(draft_id, "failed")
                            service.update_analyzer_step(
                                draft_id,
                                "error",
                                {"message": ANALYSIS_FAILED_MESSAGE, "step": step_name or "unknown"},
                            )
                    except Exception as db_error:
                        logger.exception("Failed to mark draft as failed: %s", str(db_error))

                    error_event = json.dumps({"step": "error", "status": "error", "error": ANALYSIS_FAILED_MESSAGE})
                    yield f"data: {error_event}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
            "Connection": "keep-alive",
        },
    )


@router.post(
    "/submit",
    summary="Submit case analysis for moderation review",
    description=(
        "Submit user-reviewed and edited case analysis data for moderator approval. "
        "The endpoint validates ownership, stores the edited data alongside the original "
        "AI-generated output (preserved for audit), and sets the status to `pending`. "
        "Moderators can then approve or reject the submission. Requires authentication."
    ),
    response_model=SubmitForApprovalResponse,
    responses={
        400: {"description": "Draft already submitted or in a non-submittable state."},
        401: {"description": "Unable to identify the authenticated user."},
        403: {"description": "The draft belongs to a different user."},
        404: {"description": "Draft not found."},
    },
)
def submit_for_approval(
    body: SubmitForApprovalRequest,
    user: dict[str, Any] = Depends(require_user),
    service: SuggestionService = Depends(get_suggestion_service),
) -> SubmitForApprovalResponse:
    with logfire.span("submit_for_approval", draft_id=body.draft_id):
        # Get the full record to verify it exists
        record = service.get_case_analyzer_full(body.draft_id)

        if not record:
            logger.error("Draft not found: %d", body.draft_id)
            raise HTTPException(status_code=404, detail="Draft not found")

        _require_draft_owner(record, user, body.draft_id, "submit")

        # Check that the draft is in a submittable state
        current_status = record.get("moderation_status")
        if current_status in SUBMITTED_STATUSES:
            logger.warning(
                "Draft %d already submitted (status: %s)",
                body.draft_id,
                current_status,
            )
            raise HTTPException(
                status_code=400,
                detail=f"Draft already submitted for moderation (status: {current_status})",
            )

        try:
            service.set_submitted_data(body.draft_id, body.submitted_data)

            return SubmitForApprovalResponse(
                draft_id=body.draft_id,
                status="pending",
                message="Successfully submitted for moderation approval",
            )
        except (SuggestionAlreadyModeratedError, PendingDecisionUpdateError) as e:
            raise HTTPException(status_code=409, detail="The draft is already being moderated.") from e
        except Exception as e:
            logger.exception("Failed to submit draft %d: %s", body.draft_id, str(e))
            raise HTTPException(status_code=500, detail="Failed to submit for approval") from e


@router.get(
    "/my-analyses",
    summary="List the authenticated user's case analyses",
    description=(
        "Returns a summary of every case analysis draft created by the authenticated user, "
        "regardless of status (draft, analyzing, completed, pending, approved, rejected). "
        "Requires authentication."
    ),
)
async def list_my_analyses(
    user: dict[str, Any] = Depends(require_user),
    service: SuggestionService = Depends(get_suggestion_service),
) -> list[UserAnalysisSummary]:
    user_email = extract_user_identity(user)
    if not user_email:
        raise HTTPException(status_code=401, detail="Unable to identify user")

    results = service.list_user_case_analyses(user_email)
    return [UserAnalysisSummary(**r) for r in results]


@router.get(
    "/draft/{draft_id}",
    summary="Recover a draft's analysis state",
    description=(
        "Fetch the full draft data (jurisdiction info, analyzer step results, PDF URL) "
        "to restore the client-side form after a page reload or network interruption. "
        "Only available for drafts that have not yet been submitted for moderation "
        "(i.e. not in `pending`, `approved`, or `rejected` status). Requires authentication."
    ),
    responses={
        400: {"description": "Draft already submitted and cannot be recovered for editing."},
        403: {"description": "The draft belongs to a different user."},
        404: {"description": "Draft not found."},
    },
)
async def get_draft_for_recovery(
    draft_id: int,
    user: dict[str, Any] = Depends(require_user),
    service: SuggestionService = Depends(get_suggestion_service),
) -> DraftRecoveryResponse:
    record = service.get_case_analyzer_full(draft_id)
    if not record:
        raise HTTPException(status_code=404, detail="Draft not found")

    _require_draft_owner(record, user, draft_id, "access")

    # Check status - don't allow recovery of already-submitted drafts
    status = record.get("moderation_status")
    if status in SUBMITTED_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Draft already submitted (status: {status}). Cannot recover.",
        )

    # Parse data columns
    def _parse_json(val: Any) -> dict[str, Any] | None:
        if val is None:
            return None
        if isinstance(val, dict):
            return dict(val)
        try:
            return json.loads(val)
        except TypeError, ValueError:
            return None

    legacy_data = _parse_json(record.get("data")) or {}
    analyzer_data = _parse_json(record.get("analyzer")) or {}
    analyzer_data.pop("error", None)

    # Extract jurisdiction info - first from analyzer data, then legacy data
    jurisdiction_info: JurisdictionInfo | None = None
    raw_jurisdiction = analyzer_data.get("jurisdiction") or legacy_data.get("jurisdiction")
    if raw_jurisdiction and isinstance(raw_jurisdiction, dict):
        jurisdiction_info = JurisdictionInfo(**raw_jurisdiction)
    elif legacy_data.get("precise_jurisdiction"):
        jurisdiction_info = JurisdictionInfo(
            precise_jurisdiction=legacy_data.get("precise_jurisdiction", ""),
            jurisdiction_code=legacy_data.get("jurisdiction_code", ""),
            legal_system_type=legacy_data.get("legal_system_type", ""),
            confidence=legacy_data.get("jurisdiction_confidence", "low"),
            reasoning=legacy_data.get("jurisdiction_reasoning", ""),
        )

    created_at = record.get("created_at")
    created_at_str = None
    if created_at and hasattr(created_at, "isoformat"):
        created_at_str = created_at.isoformat()

    return DraftRecoveryResponse(
        draft_id=draft_id,
        status=status or "draft",
        file_name=legacy_data.get("file_name"),
        pdf_url=legacy_data.get("pdf_url"),
        jurisdiction_info=jurisdiction_info,
        analyzer_data=analyzer_data,
        case_citation=record.get("case_citation"),
        created_at=created_at_str,
    )
