from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.dependencies import get_db
from app.models.job import Job
from app.models.user import User
from app.schemas.job import JobCreate, JobResponse

import requests
from app.schemas.job import JobDiscoveryRequest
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
    return db.query(Job).order_by(Job.discovered_at.desc()).all()

@router.get("/matched")
def get_user_matched_jobs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_matched_jobs(
        db=db,
        user_id=current_user.id,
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
        )

        return result

    except requests.RequestException:
        raise HTTPException(
            status_code=502,
            detail="Job source is temporarily unavailable",
        )