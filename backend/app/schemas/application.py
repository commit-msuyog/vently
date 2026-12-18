from datetime import datetime

from pydantic import BaseModel, ConfigDict
from typing import Literal


class ApplicationCreate(BaseModel):
    notes: str | None = None


class ApplicationResponse(BaseModel):
    id: int
    user_id: int
    job_id: int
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
    review_status: Literal[
        "approved",
        "rejected",
    ]

    approved_cover_letter: str | None = None

class ApplicationCoverLetterUpdate(BaseModel):
    cover_letter: str
