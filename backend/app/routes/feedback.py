import logging
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status

from app.auth import extract_user_identity, optional_user, require_editor_or_admin, verify_frontend_request
from app.schemas.feedback import FeedbackDetail, FeedbackPendingItem, FeedbackResponse, FeedbackSubmit, FeedbackUpdate
from app.schemas.responses import StatusMessage
from app.services.email_notifications import send_feedback_notification
from app.services.suggestions import SuggestionService

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/feedback",
    tags=["Feedback"],
    dependencies=[Depends(verify_frontend_request)],
)


def get_feedback_service() -> SuggestionService:
    return SuggestionService()


@router.post(
    "",
    summary="Submit entity feedback",
    description=(
        "Report an error, suggest a correction, or leave a comment on an existing CoLD record. "
        "Authentication is optional — anonymous submissions are accepted but authenticated users "
        "can track their submissions."
    ),
    response_model=FeedbackResponse,
    status_code=status.HTTP_201_CREATED,
)
async def submit_feedback(
    body: FeedbackSubmit,
    request: Request,
    background_tasks: BackgroundTasks,
    user: dict[str, Any] | None = Depends(optional_user),
    service: SuggestionService = Depends(get_feedback_service),
) -> FeedbackResponse:
    token_sub = extract_user_identity(user)
    try:
        new_id = service.save_entity_feedback(
            entity_type=body.entity_type,
            entity_id=body.entity_id,
            entity_title=body.entity_title,
            feedback_type=body.feedback_type,
            message=body.message,
            submitter_email=body.submitter_email,
            token_sub=token_sub,
            client_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent"),
        )
        background_tasks.add_task(
            send_feedback_notification,
            new_id,
            body.entity_type,
            body.entity_id,
            body.entity_title,
            body.feedback_type,
            body.message,
            body.submitter_email,
        )
        return FeedbackResponse(id=new_id)
    except Exception as e:
        logger.exception("Failed to save feedback entity_type=%s entity_id=%s", body.entity_type, body.entity_id)
        raise HTTPException(status_code=500, detail="Failed to save feedback") from e


@router.get(
    "/pending",
    summary="List pending feedback",
    description="Returns all feedback items awaiting moderation. Requires editor or admin role.",
)
async def list_pending(
    _: dict[str, Any] = Depends(require_editor_or_admin),
    service: SuggestionService = Depends(get_feedback_service),
) -> list[FeedbackPendingItem]:
    results = service.list_pending_feedback()
    return [FeedbackPendingItem(**r) for r in results]


@router.get(
    "/{feedback_id}",
    summary="Get feedback detail",
    description="Retrieve full details for a single feedback item. Requires editor or admin role.",
    response_model=FeedbackDetail,
    responses={404: {"description": "Feedback item not found."}},
)
async def get_feedback(
    feedback_id: int,
    _: dict[str, Any] = Depends(require_editor_or_admin),
    service: SuggestionService = Depends(get_feedback_service),
) -> FeedbackDetail:
    record = service.get_feedback_by_id(feedback_id)
    if not record:
        raise HTTPException(status_code=404, detail="Feedback not found")
    return FeedbackDetail(**record)


@router.patch(
    "/{feedback_id}",
    summary="Update feedback status",
    description="Change the moderation status of a feedback item (e.g. pending → resolved). Requires editor or admin role.",
    responses={404: {"description": "Feedback item not found."}},
)
async def update_feedback(
    feedback_id: int,
    body: FeedbackUpdate,
    _: dict[str, Any] = Depends(require_editor_or_admin),
    service: SuggestionService = Depends(get_feedback_service),
) -> StatusMessage:
    updated = service.update_feedback_status(feedback_id, body.moderation_status)
    if not updated:
        raise HTTPException(status_code=404, detail="Feedback not found")
    return StatusMessage(status="ok", message=f"Feedback #{feedback_id} marked as {body.moderation_status}")
