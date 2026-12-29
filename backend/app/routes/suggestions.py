import logging
from collections.abc import Awaitable, Callable, Generator
from contextlib import contextmanager
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query, Request, Response, status
from pydantic import BaseModel

from app.auth import extract_user_identity, has_editor_access, require_editor_or_admin, require_user, verify_frontend_request
from app.schemas.responses import ModerationSummaryItem, PendingSuggestionItem, StatusMessage, SuggestionDetailItem
from app.schemas.suggestions import (
    CourtDecisionComparisonResponse,
    CourtDecisionCreateRequest,
    CourtDecisionMatches,
    CourtDecisionSuggestion,
    CourtDecisionUpdateRequest,
    DomesticInstrumentSuggestion,
    InternationalInstrumentSuggestion,
    LiteratureSuggestion,
    NewCourtDecisionField,
    NewCourtDecisionResponse,
    ReconcileCourtDecisionRequest,
    ReconcileCreationRequest,
    RegionalInstrumentSuggestion,
    SameDateDecisionsResponse,
    SuggestionPayload,
    SuggestionResponse,
)
from app.services.case_analysis_store import AnalysisUnfinishedError, CaseAnalysisStore, PendingDecisionWriteError
from app.services.court_decision_update import (
    CourtDecisionAmbiguousError,
    CourtDecisionChangedError,
    CourtDecisionNotFoundError,
    CourtDecisionNotWrittenError,
    search_court_decisions,
)
from app.services.email_notifications import send_new_suggestion_notification
from app.services.moderation import (
    CASE_ANALYZER,
    MODERATION_CATEGORIES,
    CreatedRecordExistsError,
    CreationRefusedError,
    CreationVerificationError,
    ModerationCategory,
    ModerationService,
    NocoDBUnavailableError,
    StaleReconciliationError,
    SubmittedPdfMissingError,
    SuggestedEditError,
    UnknownCategoryError,
    category_for_slug,
    wake_nocodb,
)
from app.services.nocodb import WriteOutcomeUnknownError
from app.services.proposed_court_decision import (
    CITATION_FIELD,
    DATE_FIELD,
    AnalysisChangedError,
    FieldSelection,
    ProposedCourtDecision,
    StructuredDataError,
    pdf_file_name,
    propose_court_decision,
    submitted_pdf,
)
from app.services.suggestions import (
    TERMINAL_STATUSES,
    SuggestionAlreadyModeratedError,
    SuggestionNotFoundError,
    SuggestionService,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/suggestions",
    tags=["Suggestions"],
    dependencies=[Depends(verify_frontend_request)],
)


def _reviewed_fields(decision: ProposedCourtDecision) -> list[NewCourtDecisionField]:
    return [NewCourtDecisionField(field=field, value=value) for field, value in decision.fields.items()]


def _listed_analysis(analysis: dict[str, Any]) -> dict[str, Any]:
    """Return an analysis with what the list shows of its proposal, or only its citation when it has none."""
    try:
        proposal = propose_court_decision(analysis)
    except StructuredDataError:
        return analysis
    return {
        **analysis,
        "case_citation": proposal.values.get(CITATION_FIELD) or analysis["case_citation"],
        "jurisdiction": proposal.jurisdiction,
        "decision_date": proposal.values.get(DATE_FIELD),
    }


def get_suggestion_service() -> SuggestionService:
    return SuggestionService()


def get_case_analysis_store() -> CaseAnalysisStore:
    return CaseAnalysisStore()


def get_moderation_service(
    suggestions: SuggestionService = Depends(get_suggestion_service),
    analyses: CaseAnalysisStore = Depends(get_case_analysis_store),
) -> ModerationService:
    return ModerationService(suggestions, analyses)


@router.post(
    "/",
    summary="Submit a new data suggestion (generic)",
    description=(
        "Submit a free-form data contribution for moderator review. The payload is stored as-is "
        "in a separate suggestions table. Use the typed endpoints below (court-decisions, "
        "domestic-instruments, etc.) for structured submissions. Requires authentication."
    ),
    response_model=SuggestionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def submit_suggestion(
    body: SuggestionPayload,
    request: Request,
    background_tasks: BackgroundTasks,
    user: dict[str, Any] = Depends(require_user),
    service: SuggestionService = Depends(get_suggestion_service),
) -> SuggestionResponse:
    try:
        payload = {
            **body.data,
            **({"submitter_email": body.submitter_email} if body.submitter_email else {}),
            **({"submitter_comments": body.submitter_comments} if body.submitter_comments else {}),
        }
        new_id = service.save_suggestion(
            payload=payload,
            table="generic",
            client_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
            source=body.source,
            user=user,
        )
        background_tasks.add_task(send_new_suggestion_notification, "generic", new_id, payload, user)
        return SuggestionResponse(id=new_id)
    except Exception as e:
        logger.exception("Failed to save generic suggestion source=%s", body.source)
        raise HTTPException(status_code=500, detail="Failed to save suggestion") from e


_TYPED_SUGGESTION_ROUTES: list[tuple[str, str, str, str, type]] = [
    ("/court-decisions", "Court Decision", "court_decision", "court_decisions", CourtDecisionSuggestion),
    (
        "/domestic-instruments",
        "Domestic Instrument",
        "domestic_instrument",
        "domestic_instruments",
        DomesticInstrumentSuggestion,
    ),
    (
        "/regional-instruments",
        "Regional Instrument",
        "regional_instrument",
        "regional_instruments",
        RegionalInstrumentSuggestion,
    ),
    (
        "/international-instruments",
        "International Instrument",
        "international_instrument",
        "international_instruments",
        InternationalInstrumentSuggestion,
    ),
    ("/literature", "Literature", "literature", "literature", LiteratureSuggestion),
]


def _make_typed_handler(category: str, table: str, body_type: type[BaseModel]) -> Callable[..., Awaitable[SuggestionResponse]]:
    async def handler(
        body: body_type,  # type: ignore[valid-type]
        request: Request,
        background_tasks: BackgroundTasks,
        user: dict[str, Any] = Depends(require_user),
        source: str | None = Header(None),
        service: SuggestionService = Depends(get_suggestion_service),
    ) -> SuggestionResponse:
        try:
            payload = {"category": category, **body.model_dump()}
            new_id = service.save_suggestion(
                payload=payload,
                table=table,
                client_ip=request.client.host if request.client else None,
                user_agent=request.headers.get("User-Agent"),
                source=source,
                user=user,
            )
            background_tasks.add_task(send_new_suggestion_notification, table, new_id, payload, user)
            return SuggestionResponse(id=new_id)
        except Exception as e:
            logger.exception("Failed to save suggestion category=%s table=%s", category, table)
            raise HTTPException(status_code=500, detail="Failed to save suggestion") from e

    return handler


for _path, _label, _category, _table, _body_type in _TYPED_SUGGESTION_ROUTES:
    _handler = _make_typed_handler(_category, _table, _body_type)
    router.add_api_route(
        _path,
        _handler,
        methods=["POST"],
        summary=f"Submit a new {_label} suggestion",
        response_model=SuggestionResponse,
        status_code=status.HTTP_201_CREATED,
    )


# Moderation endpoints


def _category_or_404(slug: str) -> ModerationCategory:
    try:
        return category_for_slug(slug)
    except UnknownCategoryError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e


@contextmanager
def _decision_errors(action: str, slug: str, suggestion_id: int) -> Generator[None]:
    """Map a moderation decision's failures to HTTP errors.

    404 (missing), 409 (already decided, unfinished analysis, suggested edit, record changed or still there, or
    CoLD ID shared), 422 (the analysis cannot be published as text), 502 (NocoDB is unavailable, saved nothing or
    did not confirm the change) or 500.
    """
    try:
        yield
    except SuggestionNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Suggestion not found") from e
    except SubmittedPdfMissingError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e
    except (
        SuggestionAlreadyModeratedError,
        AnalysisUnfinishedError,
        SuggestedEditError,
        PendingDecisionWriteError,
        StaleReconciliationError,
    ) as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e)) from e
    except CourtDecisionNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"No court decision found for {e}") from e
    except CourtDecisionChangedError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{e} or the analysis has changed. Compare them again before updating.",
        ) from e
    except AnalysisChangedError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"{e}. Review it again before approving.") from e
    except CourtDecisionAmbiguousError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"{e}. Correct them in NocoDB first.") from e
    except CreatedRecordExistsError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"{e}.") from e
    except (
        CourtDecisionNotWrittenError,
        CreationRefusedError,
        CreationVerificationError,
        NocoDBUnavailableError,
        WriteOutcomeUnknownError,
    ) as e:
        logger.exception("Failed to %s suggestion category=%s id=%d", action, slug, suggestion_id)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"{e}.") from e
    except StructuredDataError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"{e}. It cannot be published.") from e
    except Exception as e:
        logger.exception("Failed to %s suggestion category=%s id=%d", action, slug, suggestion_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to {action} suggestion",
        ) from e


@router.get(
    "/moderation/summary",
    summary="Moderation queue summary",
    description=(
        "Returns the number of pending suggestions in each moderation category "
        "(court decisions, instruments, literature, case analyzer, feedback). "
        "Requires editor or admin role."
    ),
)
async def moderation_summary(
    _: dict[str, Any] = Depends(require_editor_or_admin),
    service: SuggestionService = Depends(get_suggestion_service),
) -> list[ModerationSummaryItem]:
    try:
        counts = service.count_pending_by_category()
        return [
            ModerationSummaryItem(
                category=category.slug,
                label=category.label,
                pending_count=counts.get(category.table, 0),
            )
            for category in MODERATION_CATEGORIES
        ] + [
            ModerationSummaryItem(
                category="feedback",
                label="Entity Feedback",
                pending_count=counts.get("feedback", 0),
            )
        ]
    except Exception as e:
        logger.exception("Failed to fetch moderation summary for user")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch moderation summary",
        ) from e


@router.get(
    "/pending/{category}",
    summary="List pending suggestions in a category",
    description=(
        "Returns all pending suggestions for the specified category slug. "
        "For `case-analyzer`, set `show_all=true` to include non-pending items. "
        "Requires editor or admin role.\n\n"
        "**Category slugs:** `case-analyzer`, `court-decisions`, `domestic-instruments`, "
        "`regional-instruments`, `international-instruments`, `literature`. "
        "Entity feedback has its own endpoints under `/feedback`."
    ),
)
async def list_pending_suggestions(
    category: str,
    show_all: bool = False,
    _: dict[str, Any] = Depends(require_editor_or_admin),
    service: SuggestionService = Depends(get_suggestion_service),
    analyses: CaseAnalysisStore = Depends(get_case_analysis_store),
) -> list[PendingSuggestionItem]:
    moderation_category = _category_or_404(category)
    try:
        if moderation_category == CASE_ANALYZER:
            rows = [_listed_analysis(analysis) for analysis in analyses.list_analyses(pending_only=not show_all)]
        else:
            rows = service.list_pending(moderation_category.table)
        return [PendingSuggestionItem(**r) for r in rows]
    except Exception as e:
        logger.exception("Failed to fetch pending suggestions category=%s", category)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch pending suggestions",
        ) from e


@router.get(
    "/{category}/{suggestion_id}",
    summary="Get specific suggestion details",
    description=(
        "Authenticated users can retrieve details for their own submissions. "
        "Editors and admins can access any suggestion for moderation. "
        "Opening an undecided case analysis also starts NocoDB, which its moderation needs."
    ),
)
async def get_suggestion_detail(
    category: str,
    suggestion_id: int,
    background_tasks: BackgroundTasks,
    user: dict[str, Any] = Depends(require_user),
    service: SuggestionService = Depends(get_suggestion_service),
    analyses: CaseAnalysisStore = Depends(get_case_analysis_store),
) -> SuggestionDetailItem:
    table = _category_or_404(category).table

    is_moderator = has_editor_access(user)

    if not is_moderator and table == CASE_ANALYZER.table:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions for this category",
        )

    token_sub = None if is_moderator else extract_user_identity(user)
    if not is_moderator and not token_sub:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Unable to verify submission ownership",
        )

    try:
        if table == CASE_ANALYZER.table:
            item = analyses.get(suggestion_id)
        else:
            item = service.get_suggestion_by_id(table, suggestion_id, token_sub=token_sub)
        if not item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Suggestion not found or not accessible",
            )
        if not is_moderator:
            item.pop("token_sub", None)
        if table == CASE_ANALYZER.table:
            item.pop("analyzer", None)
            pdf_url, file_name = submitted_pdf(item)
            item["submitted_pdf_name"] = pdf_file_name(pdf_url, file_name) if pdf_url else None
            try:
                proposal = propose_court_decision(item)
            except StructuredDataError as e:
                item["unpublishable_reason"] = str(e)
            else:
                item["proposed_fields"] = _reviewed_fields(proposal)
                item["search_text"] = proposal.search_text or None
        if table == CASE_ANALYZER.table and item.get("moderation_status") not in TERMINAL_STATUSES:
            item["pending_court_decision"] = (item.get("data") or {}).get("pending_court_decision")
            background_tasks.add_task(wake_nocodb)
        return SuggestionDetailItem(**item)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Failed to fetch suggestion category=%s id=%d", category, suggestion_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch suggestion",
        ) from e


@router.post(
    "/{category}/{suggestion_id}/approve",
    summary="Approve a suggestion",
    description=(
        "Mark a suggestion as approved and insert its data into the main CoLD database. "
        "For case-analyzer suggestions, this runs the full approval pipeline. "
        "For other categories, the payload is written directly to the target table and linked to the "
        "jurisdictions and existing themes it names. "
        "Returns status `partial` and names what was not saved, if anything, or what may be missing after "
        "approving a case analysis. "
        "Returns 404 when the suggestion does not exist and 409 when it was already approved or rejected, "
        "when it is an unfinished case analysis, or when it edits an existing record, which has to be changed in NocoDB; "
        "an interrupted case analysis insert requires verification before retrying. Requires editor or admin role."
    ),
)
def approve_suggestion(
    category: str,
    suggestion_id: int,
    user: dict[str, Any] = Depends(require_editor_or_admin),
    moderation: ModerationService = Depends(get_moderation_service),
) -> StatusMessage:
    moderation_category = _category_or_404(category)
    moderator_email = extract_user_identity(user) or "unknown"
    with _decision_errors("approve", category, suggestion_id):
        saved = moderation.approve(moderation_category, suggestion_id, moderator_email)
    if saved.unsaved_fields:
        outcome = "these may be missing" if moderation_category == CASE_ANALYZER else "this was not saved"
        return StatusMessage(
            status="partial",
            message=(
                f"The suggestion was approved, but {outcome}: {', '.join(saved.unsaved_fields)}. "
                f"Check record {saved.record_id} in NocoDB and add what is missing there."
            ),
        )
    return StatusMessage(status="success", message="Suggestion approved successfully")


@router.get("/case-analyzer/court-decisions/search", summary="Find live court decisions by title, citation, or CoLD ID")
def find_decisions_for_moderation(
    query: str = Query(min_length=1),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=5, ge=1, le=100),
    _: dict[str, Any] = Depends(require_editor_or_admin),
) -> CourtDecisionMatches:
    return CourtDecisionMatches.model_validate(search_court_decisions(query, page, page_size))


@router.get(
    "/case-analyzer/{suggestion_id}/pdf",
    summary="Open the PDF a case analysis was made from",
    description=(
        "Returns the submitted PDF, to check an analysis against it. "
        "Returns 404 when the suggestion does not exist or has no PDF. Requires editor or admin role."
    ),
    response_class=Response,
    responses={200: {"content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}}}},
)
def open_submitted_pdf(
    suggestion_id: int,
    _: dict[str, Any] = Depends(require_editor_or_admin),
    moderation: ModerationService = Depends(get_moderation_service),
) -> Response:
    with _decision_errors("open the PDF of", CASE_ANALYZER.slug, suggestion_id):
        pdf = moderation.read_submitted_pdf(suggestion_id)
    return Response(
        pdf.content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{quote(pdf.name, safe='')}",
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get(
    "/case-analyzer/{suggestion_id}/same-date-decisions",
    summary="Find live court decisions with the jurisdiction and judgment date of a case analysis",
    description=(
        "Suggests existing court decisions that may be the analyzed one, however they are cited. "
        "Changes nothing. Returns 404 when the suggestion does not exist. Requires editor or admin role."
    ),
)
def find_same_date_decisions(
    suggestion_id: int,
    _: dict[str, Any] = Depends(require_editor_or_admin),
    moderation: ModerationService = Depends(get_moderation_service),
) -> SameDateDecisionsResponse:
    with _decision_errors("find decisions like", CASE_ANALYZER.slug, suggestion_id):
        decisions = moderation.find_same_date_decisions(suggestion_id)
    return SameDateDecisionsResponse.model_validate(decisions)


@router.post(
    "/case-analyzer/{suggestion_id}/reconcile-creation", summary="Record the verified outcome of an interrupted creation"
)
def reconcile_creation(
    suggestion_id: int,
    body: ReconcileCreationRequest,
    user: dict[str, Any] = Depends(require_editor_or_admin),
    moderation: ModerationService = Depends(get_moderation_service),
) -> StatusMessage:
    with _decision_errors("reconcile", CASE_ANALYZER.slug, suggestion_id):
        moderation.reconcile_creation(
            suggestion_id, body.operation_id, body.record_id, extract_user_identity(user) or "unknown"
        )
    if body.record_id is None:
        return StatusMessage(status="pending", message="No new record is in NocoDB. The analysis is ready for review again.")
    return StatusMessage(status="success", message=f"Creation of record {body.record_id} verified. The analysis is approved.")


@router.post("/case-analyzer/{suggestion_id}/reconcile", summary="Record the verified outcome of an interrupted update")
def reconcile_court_decision(
    suggestion_id: int,
    body: ReconcileCourtDecisionRequest,
    user: dict[str, Any] = Depends(require_editor_or_admin),
    moderation: ModerationService = Depends(get_moderation_service),
) -> StatusMessage:
    with _decision_errors("reconcile", CASE_ANALYZER.slug, suggestion_id):
        moderation.reconcile_court_decision(
            suggestion_id, body.operation_id, body.saved_fields, extract_user_identity(user) or "unknown"
        )
    if not body.saved_fields:
        return StatusMessage(status="pending", message="No fields were saved. The analysis is ready for review again.")
    return StatusMessage(status="success", message="Verified changes recorded. The analysis is approved.")


@router.get(
    "/case-analyzer/{suggestion_id}/court-decisions",
    summary="Preview the court decision a case analysis would create",
    description=(
        "Returns every field that approving a case analysis as a new court decision can publish, with its value. "
        "Changes nothing. Returns 404 when the suggestion does not exist. Requires editor or admin role."
    ),
)
def preview_court_decision(
    suggestion_id: int,
    _: dict[str, Any] = Depends(require_editor_or_admin),
    moderation: ModerationService = Depends(get_moderation_service),
) -> NewCourtDecisionResponse:
    with _decision_errors("preview", CASE_ANALYZER.slug, suggestion_id):
        decision = moderation.preview_court_decision(suggestion_id)
    return NewCourtDecisionResponse(
        version=decision.version,
        fields=_reviewed_fields(decision),
    )


@router.post(
    "/case-analyzer/{suggestion_id}/court-decisions",
    summary="Create a court decision from chosen fields of a case analysis",
    description=(
        "Creates a court decision with only the chosen fields of a case analysis and marks the suggestion as "
        "approved. Returns status `partial` when the decision was created but its jurisdiction or PDF may be "
        "missing. Returns 404 when the suggestion does not exist, and 409 when it was already approved or "
        "rejected, the analysis is unfinished or it changed since the preview. If the insert is interrupted, "
        "check pendingCourtDecision on the analysis before retrying. Requires editor or admin role."
    ),
)
def create_court_decision(
    suggestion_id: int,
    body: CourtDecisionCreateRequest,
    user: dict[str, Any] = Depends(require_editor_or_admin),
    moderation: ModerationService = Depends(get_moderation_service),
) -> StatusMessage:
    moderator_email = extract_user_identity(user) or "unknown"
    with _decision_errors("approve", CASE_ANALYZER.slug, suggestion_id):
        created = moderation.create_court_decision(suggestion_id, FieldSelection(body.fields, body.version), moderator_email)
    if created.unsaved_fields:
        return StatusMessage(
            status="partial",
            message=(
                f"The new court decision was created, but these may be missing: {', '.join(created.unsaved_fields)}. "
                f"Check record {created.record_id} in NocoDB and add what is missing there."
            ),
        )
    return StatusMessage(status="success", message="The new court decision was created with the chosen fields")


@router.get(
    "/case-analyzer/{suggestion_id}/court-decisions/{cold_id}",
    summary="Compare a case analysis with an existing court decision",
    description=(
        "Returns the fields in which a case analysis differs from an existing court decision, with the current "
        "and the proposed value of each. Changes nothing. Returns 404 when the suggestion or the court decision "
        "does not exist. Requires editor or admin role."
    ),
)
def compare_with_court_decision(
    suggestion_id: int,
    cold_id: str,
    _: dict[str, Any] = Depends(require_editor_or_admin),
    moderation: ModerationService = Depends(get_moderation_service),
) -> CourtDecisionComparisonResponse:
    with _decision_errors("compare", CASE_ANALYZER.slug, suggestion_id):
        comparison = moderation.compare_with_court_decision(suggestion_id, cold_id)
    return CourtDecisionComparisonResponse.model_validate(comparison)


@router.patch(
    "/case-analyzer/{suggestion_id}/court-decisions/{cold_id}",
    summary="Update an existing court decision from a case analysis",
    description=(
        "Writes the chosen fields of a case analysis to an existing court decision, instead of creating a new one, "
        "and marks the suggestion as approved. Other fields of the court decision stay unchanged. "
        "Returns status `partial` when the jurisdiction or PDF could not be added. "
        "Returns 404 when the suggestion or the court decision does not exist, and 409 when the suggestion was "
        "already approved or rejected, the analysis is unfinished, the court decision changed since it was compared "
        "or several court decisions have the CoLD ID. Returns 502 when NocoDB saved nothing or did not confirm the change. "
        "Requires editor or admin role."
    ),
)
def update_court_decision(
    suggestion_id: int,
    cold_id: str,
    body: CourtDecisionUpdateRequest,
    user: dict[str, Any] = Depends(require_editor_or_admin),
    moderation: ModerationService = Depends(get_moderation_service),
) -> StatusMessage:
    moderator_email = extract_user_identity(user) or "unknown"
    with _decision_errors("update a court decision from", CASE_ANALYZER.slug, suggestion_id):
        update = moderation.update_court_decision(suggestion_id, cold_id, body.fields, body.version, moderator_email)
    if update.failed_fields:
        return StatusMessage(
            status="partial",
            message=f"{update.cold_id} was updated, but these could not be added: {', '.join(update.failed_fields)}. Add them in NocoDB.",
        )
    return StatusMessage(status="success", message=f"{update.cold_id} was updated successfully")


@router.post(
    "/{category}/{suggestion_id}/reject",
    summary="Reject a suggestion",
    description=(
        "Mark a pending suggestion as rejected. The record is preserved for audit but not inserted into CoLD. "
        "Returns 404 when the suggestion does not exist and 409 when it was already approved or rejected, "
        "or when it is an unfinished case analysis. Requires editor or admin role."
    ),
)
def reject_suggestion(
    category: str,
    suggestion_id: int,
    user: dict[str, Any] = Depends(require_editor_or_admin),
    moderation: ModerationService = Depends(get_moderation_service),
) -> StatusMessage:
    moderation_category = _category_or_404(category)
    moderator_email = extract_user_identity(user) or "unknown"
    with _decision_errors("reject", category, suggestion_id):
        moderation.reject(moderation_category, suggestion_id, moderator_email)
    return StatusMessage(status="success", message="Suggestion rejected successfully")


@router.delete(
    "/{category}/{suggestion_id}",
    summary="Delete a suggestion",
    description="Permanently remove a suggestion. Only supported for the `case-analyzer` category. Requires editor or admin role.",
)
def delete_suggestion(
    category: str,
    suggestion_id: int,
    _: dict[str, Any] = Depends(require_editor_or_admin),
    analyses: CaseAnalysisStore = Depends(get_case_analysis_store),
) -> StatusMessage:
    if category != CASE_ANALYZER.slug:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Delete is only supported for case-analyzer",
        )

    with _decision_errors("delete", category, suggestion_id):
        analyses.delete(suggestion_id)
    return StatusMessage(status="success", message="Suggestion deleted successfully")
