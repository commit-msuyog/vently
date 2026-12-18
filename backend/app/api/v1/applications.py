from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import datetime, timezone

from app.api.dependencies import get_current_user
from app.db.dependencies import get_db
from app.models.application import Application
from app.models.job import Job
from app.models.user import User
from app.schemas.application import (
    ApplicationCreate,
    ApplicationResponse,
    ApplicationStatusUpdate,
    ApplicationReviewUpdate,
)

from app.schemas.application import ApplicationStatusUpdate
from app.schemas.application import ApplicationCoverLetterUpdate


router = APIRouter(
    prefix="/applications",
    tags=["Applications"],
)


@router.post(
    "/{job_id}",
    response_model=ApplicationResponse,
    status_code=status.HTTP_201_CREATED,
)
def save_job_application(
    job_id: int,
    request: ApplicationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = db.query(Job).filter(Job.id == job_id).first()

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found",
        )

    existing_application = (
        db.query(Application)
        .filter(
            Application.user_id == current_user.id,
            Application.job_id == job_id,
        )
        .first()
    )

    if existing_application:
        raise HTTPException(
            status_code=409,
            detail="You have already saved this job",
        )

    application = Application(
        user_id=current_user.id,
        job_id=job_id,
        status="saved",
        notes=request.notes,
    )

    db.add(application)
    db.commit()
    db.refresh(application)

    return application


@router.get(
    "/",
    response_model=list[ApplicationResponse],
)
def get_my_applications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return (
        db.query(Application)
        .filter(Application.user_id == current_user.id)
        .order_by(Application.created_at.desc())
        .all()
    )


@router.patch(
    "/{application_id}/status",
    response_model=ApplicationResponse,
)
def update_application_status(
    application_id: int,
    request: ApplicationStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    application = (
        db.query(Application)
        .filter(
            Application.id == application_id,
            Application.user_id == current_user.id,
        )
        .first()
    )

    if not application:
        raise HTTPException(
            status_code=404,
            detail="Application not found",
        )

    application.status = request.status

    if request.status == "applied" and not application.applied_at:
        application.applied_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(application)

    return application


@router.patch(
    "/{application_id}/review",
    response_model=ApplicationResponse,
)
def review_application(
    application_id: int,
    request: ApplicationReviewUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    application = (
        db.query(Application)
        .filter(
            Application.id == application_id,
            Application.user_id == current_user.id,
        )
        .first()
    )

    if not application:
        raise HTTPException(
            status_code=404,
            detail="Application not found",
        )

    if application.review_status != "pending_review":
        raise HTTPException(
            status_code=409,
            detail="Application is not awaiting review",
        )

    if request.review_status == "approved":
        if not application.generated_cover_letter or not application.generated_cover_letter.strip():
            raise HTTPException(
                status_code=422,
                detail="Approved cover letter is required",
            )

        application.approved_cover_letter = (
            application.generated_cover_letter.strip()
        )

    else:
        application.approved_cover_letter = None

    application.review_status = request.review_status
    application.reviewed_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(application)

    return application



@router.get(
    "/{application_id}",
    response_model=ApplicationResponse,
)
def get_application_details(
    application_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    application = (
        db.query(Application)
        .filter(
            Application.id == application_id,
            Application.user_id == current_user.id,
        )
        .first()
    )

    if not application:
        raise HTTPException(
            status_code=404,
            detail="Application not found",
        )

    return application

@router.patch(
    "/{application_id}/cover-letter",
    response_model=ApplicationResponse,
)
def update_application_cover_letter(
    application_id: int,
    request: ApplicationCoverLetterUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    application = (
        db.query(Application)
        .filter(
            Application.id == application_id,
            Application.user_id == current_user.id,
        )
        .first()
    )

    if not application:
        raise HTTPException(
            status_code=404,
            detail="Application not found",
        )

    if application.review_status != "pending_review":
        raise HTTPException(
            status_code=409,
            detail="Application is not awaiting review.",
        )

    if not request.cover_letter.strip():
        raise HTTPException(
            status_code=422,
            detail="Cover letter cannot be empty.",
        )

    application.generated_cover_letter = request.cover_letter.strip()

    db.commit()
    db.refresh(application)

    return application
