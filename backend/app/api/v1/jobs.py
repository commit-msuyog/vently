
import requests

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.dependencies import get_db
from app.models.job import Job
from app.models.user import User
from app.schemas.job import (
    JobCreate,
    JobDiscoveryRequest,
    JobResponse,
    MatchedJobResponse,
)
from app.services.job_discovery import discover_jobs
from app.services.job_matching import get_matched_jobs


router = APIRouter(
    prefix="/jobs",
    tags=["Jobs"],
)


@router.post(
    "/",
    response_model=JobResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_job(
    job_data: JobCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    existing_job = (
        db.query(Job)
        .filter(Job.job_url == str(job_data.job_url))
        .first()
    )

    if existing_job:
        return existing_job

    job = Job(**job_data.model_dump())

    db.add(job)
    db.commit()
    db.refresh(job)

    return job


@router.get("/", response_model=list[JobResponse])
def list_jobs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return (
        db.query(Job)
        .order_by(Job.discovered_at.desc())
        .all()
    )


@router.get("/matched", response_model=list[MatchedJobResponse])
def get_user_matched_jobs(
    eligible_only: bool = False,
    apply_preferences: bool = False,
    min_score: float | None = Query(default=None, ge=0, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Matches, best first. Filters are off by default.

    eligible_only: hide jobs whose experience or batch you do not meet.
    apply_preferences: also hide jobs outside your preferred job types,
    locations and roles.
    """

    return get_matched_jobs(
        db=db,
        user_id=current_user.id,
        eligible_only=eligible_only,
        apply_preferences=apply_preferences,
        min_score=min_score,
    )


@router.post("/discover")
def discover_job_listings(
    request: JobDiscoveryRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        result = discover_jobs(
            db=db,
            query=request.query,
            country=request.country,
            location=request.location,
            employment_type=request.employment_type,
            greenhouse_boards=request.greenhouse_boards,
            lever_sites=request.lever_sites,
        )

        return result

    except requests.RequestException:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Job source is temporarily unavailable",
        )


@router.get("/{job_id}", response_model=JobResponse)
def get_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = db.query(Job).filter(Job.id == job_id).first()

    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )

    return job
