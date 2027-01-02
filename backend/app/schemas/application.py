from datetime import datetime

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field
from typing import Literal

from app.schemas.browser_capture import BrowserCapture
from app.schemas.job import JobSummary


class ApplicationCreate(BaseModel):
    notes: str | None = None


class ApplicationPrepareRequest(BaseModel):
    browser_capture: BrowserCapture | None = None
    # defaults to the job's own url
    application_url: AnyHttpUrl | None = None
    resume_id: int | None = None
    # prepare even when the job is not a fit (not eligible / low score)
    force: bool = False
    auto_fill: bool = False


class ApplicationResponse(BaseModel):
    id: int
    user_id: int
    job_id: int
    job: JobSummary | None = None
    application_url: str | None = None
    status: str
    match_score: float | None = None
    applied_at: datetime | None = None
    notes: str | None = None
    created_at: datetime
    generated_cover_letter: str | None = None
    approved_cover_letter: str | None = None
    review_status: str
    reviewed_at: datetime | None = None
    preparation_data: dict | None = None
    preparation_status: str
    preparation_error: str | None = None
    fill_status: str
    fill_error: str | None = None

    model_config = ConfigDict(from_attributes=True)

class ApplicationStatusUpdate(BaseModel):
    status: Literal[
        "saved",
        "applied",
        "interview",
        "rejected",
        "offer",
        "withdrawn",
    ]

class ApplicationReviewUpdate(BaseModel):
    answers: dict[str, str] = Field(default_factory=dict, max_length=80)
    review_status: Literal[
        "approved",
        "rejected",
    ]

    # edited text from the user; if empty, the generated letter is approved
    approved_cover_letter: str | None = Field(default=None, max_length=10000)

class ApplicationCoverLetterUpdate(BaseModel):
    cover_letter: str
