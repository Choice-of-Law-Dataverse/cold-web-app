from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

PDF_DATA_URL_PREFIX = "data:application/pdf;base64,"


class UploadDocumentRequest(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    file_name: str = Field(..., description="Original filename of the uploaded document")
    blob_url: str = Field(
        ...,
        pattern=f"^{PDF_DATA_URL_PREFIX}",
        description="The PDF itself as a base64 data URL (`data:application/pdf;base64,...`)",
    )


class JurisdictionInfo(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    legal_system_type: str = Field(..., description="Type of legal system (Civil-law, Common-law, or No court decision)")
    precise_jurisdiction: str = Field(..., description="Specific jurisdiction (e.g., 'Switzerland')")
    jurisdiction_code: str = Field(..., description="ISO country code (e.g., 'CH')")
    confidence: Literal["low", "medium", "high"] = Field(..., description="Confidence level of detection")
    reasoning: str = Field(..., description="Explanation of jurisdiction detection")


class UploadDocumentResponse(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    draft_id: int = Field(..., description="Database ID of the draft suggestion")


class ConfirmAnalysisRequest(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    draft_id: int = Field(..., description="Draft ID from upload response")
    jurisdiction: JurisdictionInfo | None = Field(
        None,
        description=(
            "Optional user-corrected jurisdiction. When omitted, jurisdiction is "
            "detected concurrently with the first extraction step."
        ),
    )
    jurisdiction_confirmed: bool = Field(
        False,
        description=(
            "Whether the jurisdiction in this request was explicitly confirmed or "
            "corrected by the user. Retries and recovery flows that merely echo a "
            "previously detected jurisdiction must leave this false."
        ),
    )
    resume: bool = Field(False, description="Whether to resume from last successful step (for error recovery)")


class DraftSubmittedResponse(BaseModel):
    code: Literal["draft_submitted"]
    detail: str


class AnalysisStep(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    step_name: str = Field(..., description="Name of the analysis step")
    status: Literal["in_progress", "completed", "error"] = Field(..., description="Status of this step")
    data: dict[str, Any] | None = Field(None, description="Step result data")
    error: str | None = Field(None, description="Error message if status is 'error'")


class AnalysisResult(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    draft_id: int
    case_citation: str | None = None
    abstract: str | None = None
    relevant_facts: str | None = None
    pil_provisions: list[str] | None = None
    choice_of_law_issue: str | None = None
    courts_position: str | None = None
    themes: list[str] | None = None
    confidence_scores: dict[str, str] | None = None


class SubmitForApprovalRequest(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    draft_id: int = Field(..., description="Database ID of the case analyzer draft")
    submitted_data: dict[str, Any] = Field(
        ...,
        description="User-edited data to submit for approval",
        json_schema_extra={
            "example": {
                "case_citation": "BGE 150 III 123",
                "jurisdiction": "CHE",
                "decision_date": "2024-03-15",
                "abstract": "Edited abstract...",
                "relevant_facts": "Edited facts...",
                "courts_position": "Edited position...",
            }
        },
    )


class SubmitForApprovalResponse(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    draft_id: int = Field(..., description="Database ID of the submitted draft")
    status: str = Field("pending", description="New moderation status")
    message: str = Field(..., description="Success message")


class UserAnalysisSummary(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    id: int
    created_at: str | None = None
    case_citation: str | None = None
    file_name: str | None = None
    moderation_status: str


class DraftRecoveryResponse(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    draft_id: int
    status: str
    file_name: str | None = None
    pdf_url: str | None = None
    jurisdiction_info: JurisdictionInfo | None = None
    analyzer_data: dict[str, object] = Field(default_factory=dict)
    case_citation: str | None = None
    created_at: str | None = None
