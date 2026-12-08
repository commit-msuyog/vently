from datetime import datetime

from pydantic import BaseModel, ConfigDict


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