from pydantic import BaseModel, Field


class CandidateProfileCreate(BaseModel):
    phone: str | None = Field(default=None, max_length=20)
    location: str | None = Field(default=None, max_length=255)
    summary: str | None = None
    skills: list[str] = Field(default_factory=list)
    experience: list[dict] = Field(default_factory=list)
    education: list[dict] = Field(default_factory=list)


class CandidateProfileUpdate(BaseModel):
    phone: str | None = Field(default=None, max_length=20)
    location: str | None = Field(default=None, max_length=255)
    summary: str | None = None
    skills: list[str] | None = None
    experience: list[dict] | None = None
    education: list[dict] | None = None


class CandidateProfileResponse(BaseModel):
    id: int
    user_id: int
    phone: str | None
    location: str | None
    summary: str | None
    skills: list[str]
    experience: list[dict]
    education: list[dict]

    class Config:
        from_attributes = True