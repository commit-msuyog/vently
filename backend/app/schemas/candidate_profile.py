
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator


ExperienceType = Literal[
    "full_time",
    "internship",
    "freelance",
    "contract",
    "open_source",
    "personal_project",
    "academic_project",
]


class ExperienceEntry(BaseModel):
    company: str | None = None
    job_title: str
    experience_type: ExperienceType = "personal_project"
    start_date: date | None = None
    end_date: date | None = None
    location: str | None = None
    description: str | None = None

    @model_validator(mode="after")
    def validate_dates(self):
        if self.start_date and self.end_date:
            if self.end_date < self.start_date:
                raise ValueError("End date cannot be before start date.")
        return self


class CandidateProfileCreate(BaseModel):
    phone: str | None = Field(default=None, max_length=20)
    location: str | None = Field(default=None, max_length=255)
    summary: str | None = None
    skills: list[str] = Field(default_factory=list)
    experience: list[ExperienceEntry] = Field(default_factory=list)
    education: list[dict] = Field(default_factory=list)


class CandidateProfileUpdate(BaseModel):
    phone: str | None = Field(default=None, max_length=20)
    location: str | None = Field(default=None, max_length=255)
    summary: str | None = None
    skills: list[str] | None = None
    experience: list[ExperienceEntry] | None = None
    education: list[dict] | None = None


class CandidateProfileResponse(BaseModel):
    id: int
    user_id: int
    phone: str | None
    location: str | None
    summary: str | None
    skills: list[str]
    experience: list[ExperienceEntry]
    education: list[dict]

    class Config:
        from_attributes = True
