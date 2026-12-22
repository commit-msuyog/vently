from datetime import datetime

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.services.job_sources.greenhouse import validate_board_token
from app.services.job_sources.lever import validate_site_name


class JobCreate(BaseModel):
    title: str
    company: str
    job_url: str
    source_platform: str
    location: str | None = None
    description: str | None = None
    employment_type: str | None = None
    posted_at: datetime | None = None


class JobResponse(JobCreate):
    id: int
    discovered_at: datetime

    model_config = ConfigDict(from_attributes=True)



class JobDiscoveryRequest(BaseModel):
    query: str
    country: str = "IN"
    location: str | None = None
    employment_type: str | None = None

    # company career pages to search; if left out, GREENHOUSE_BOARDS and
    # LEVER_SITES from the settings are used
    greenhouse_boards: list[str] | None = Field(default=None, max_length=20)
    lever_sites: list[str] | None = Field(default=None, max_length=20)

    @field_validator("greenhouse_boards")
    @classmethod
    def check_boards(cls, value):
        if value is None:
            return None

        return [validate_board_token(token) for token in value]

    @field_validator("lever_sites")
    @classmethod
    def check_sites(cls, value):
        if value is None:
            return None

        return [validate_site_name(site) for site in value]


class JobSummary(BaseModel):
    id: int
    title: str
    company: str
    location: str | None = None
    job_url: str
    source_platform: str
    employment_type: str | None = None

    model_config = ConfigDict(from_attributes=True)


class ScoreBreakdown(BaseModel):
    skills: float | None = None
    experience: float | None = None
    role: float | None = None
    location: float | None = None


class MatchedJobResponse(BaseModel):
    job_id: int
    title: str
    company: str
    location: str | None = None
    job_url: str
    match_score: float | None = None
    analysis_available: bool
    message: str | None = None

    # hard requirements (experience, graduation batch) and preferences
    eligible: bool = True
    ineligible_reasons: list[str] = []
    eligibility_warnings: list[str] = []
    matches_preferences: bool = True
    preference_reasons: list[str] = []
    # 1.0 = every score signal was known, lower = some data is missing
    score_confidence: float | None = None

    # the fields below are empty when the job has no analysis yet
    score_breakdown: ScoreBreakdown | None = None
    experience_details: dict[str, Any] | None = None

    matched_required_skills: list[str] = []
    missing_required_skills: list[str] = []
    matched_preferred_skills: list[str] = []
    missing_preferred_skills: list[str] = []

    relevant_projects: list[dict[str, Any]] = []
    matched_role_terms: list[str] = []
    missing_role_terms: list[str] = []
    project_evidence: dict[str, Any] | None = None
