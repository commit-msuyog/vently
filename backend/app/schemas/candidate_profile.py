
from datetime import date
from typing import Literal

from urllib.parse import urlparse

from pydantic import BaseModel, Field, field_validator, model_validator


ExperienceType = Literal[
    "full_time",
    "internship",
    "freelance",
    "contract",
    "open_source",
    "personal_project",
    "academic_project",
]


EmploymentPreference = Literal[
    "internship",
    "full_time",
    "part_time",
    "contract",
]


def clean_url(value: str | None) -> str | None:
    """Trim, add https:// when missing and check it looks like a web link."""

    if value is None:
        return None

    value = value.strip()

    if not value:
        return None

    if "://" not in value:
        value = "https://" + value

    parsed = urlparse(value)

    if (
        parsed.scheme not in ("http", "https")
        or not parsed.hostname
        or "." not in parsed.hostname
        or len(value) > 500
    ):
        raise ValueError("Enter a valid web link, e.g. https://github.com/name")

    return value


def clean_text_list(values: list[str] | None) -> list[str] | None:
    """Strip items, drop empty ones and repeats (case-insensitive)."""

    if values is None:
        return None

    cleaned = []
    seen = set()

    for item in values:
        item = item.strip()

        if item and item.lower() not in seen:
            seen.add(item.lower())
            cleaned.append(item)

    return cleaned


class ProfileExtras(BaseModel):
    """Links and job preferences, shared by create and update."""

    linkedin_url: str | None = None
    github_url: str | None = None
    portfolio_url: str | None = None
    graduation_year: int | None = Field(default=None, ge=1990, le=2100)
    desired_roles: list[str] | None = None
    preferred_locations: list[str] | None = None
    preferred_employment_types: list[EmploymentPreference] | None = None

    @field_validator("linkedin_url", "github_url", "portfolio_url")
    @classmethod
    def validate_links(cls, value):
        return clean_url(value)

    @field_validator(
        "desired_roles",
        "preferred_locations",
        "preferred_employment_types",
    )
    @classmethod
    def validate_lists(cls, value):
        return clean_text_list(value)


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


class CandidateProfileCreate(ProfileExtras):
    phone: str | None = Field(default=None, max_length=20)
    location: str | None = Field(default=None, max_length=255)
    summary: str | None = None
    skills: list[str] = Field(default_factory=list)
    experience: list[ExperienceEntry] = Field(default_factory=list)
    education: list[dict] = Field(default_factory=list)


class CandidateProfileUpdate(ProfileExtras):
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
    linkedin_url: str | None = None
    github_url: str | None = None
    portfolio_url: str | None = None
    graduation_year: int | None = None
    desired_roles: list[str] = []
    preferred_locations: list[str] = []
    preferred_employment_types: list[str] = []
    skills: list[str]
    experience: list[ExperienceEntry]
    education: list[dict]

    class Config:
        from_attributes = True
