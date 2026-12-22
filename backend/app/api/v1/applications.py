from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import datetime, timezone

from app.api.dependencies import get_current_user
from app.db.dependencies import get_db
from app.models.application import Application
from app.models.job import Job
from app.models.resume import Resume
from app.models.user import User
from app.schemas.application import (
    ApplicationCreate,
    ApplicationResponse,
    ApplicationStatusUpdate,
    ApplicationReviewUpdate,
    ApplicationPrepareRequest,
)
from app.core.config import settings
from app.services.application_tasks import run_fill, run_prepare
from app.services.job_matching import get_job_match
from app.services.job_sources.apply_urls import default_application_url
from app.services.browser.worker import run_in_browser_thread
from app.services.url_validation import validate_application_url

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

    match = get_job_match(db, current_user.id, job_id)

    application = Application(
        user_id=current_user.id,
        job_id=job_id,
        status="saved",
        notes=request.notes,
        match_score=match["match_score"] if match else None,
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
        # the user's edited text wins, else the generated letter is approved
        edited_letter = (request.approved_cover_letter or "").strip()
        letter = edited_letter or (application.generated_cover_letter or "").strip()

        if not letter:
            raise HTTPException(
                status_code=422,
                detail="Approved cover letter is required",
            )

        application.approved_cover_letter = letter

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


@router.post(
    "/{job_id}/prepare",
    response_model=ApplicationResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def prepare_job_application(
    job_id: int,
    request: ApplicationPrepareRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Start preparing an application. Poll GET /applications/{id}."""

    job = db.query(Job).filter(Job.id == job_id).first()

    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    url = (
        str(request.application_url)
        if request.application_url
        else default_application_url(job.source_platform, job.job_url)
    )

    try:
        validate_application_url(url)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    if request.resume_id is not None:
        resume = (
            db.query(Resume)
            .filter(
                Resume.id == request.resume_id,
                Resume.user_id == current_user.id,
            )
            .first()
        )

        if not resume:
            raise HTTPException(status_code=404, detail="Resume not found")

    match = get_job_match(db, current_user.id, job_id)

    if match is not None and not request.force:
        if not match["eligible"]:
            raise HTTPException(
                status_code=422,
                detail=(
                    "Not eligible: "
                    + " ".join(match["ineligible_reasons"])
                    + " Send force=true to continue anyway."
                ),
            )

        minimum = settings.min_apply_score

        if (
            minimum
            and match["match_score"] is not None
            and match["match_score"] < minimum
        ):
            raise HTTPException(
                status_code=422,
                detail=(
                    f"Match score {match['match_score']:.0f} is below the "
                    f"minimum {minimum:.0f}. Send force=true to continue anyway."
                ),
            )

    application = (
        db.query(Application)
        .filter(
            Application.user_id == current_user.id,
            Application.job_id == job_id,
        )
        .first()
    )

    if application is None:
        application = Application(
            user_id=current_user.id,
            job_id=job_id,
            status="saved",
        )
        db.add(application)
        db.flush()

    if match is not None:
        application.match_score = match["match_score"]

    if "running" in (application.preparation_status, application.fill_status):
        raise HTTPException(
            status_code=409,
            detail="This application is already being processed.",
        )

    application.preparation_status = "running"
    application.preparation_error = None
    application.fill_status = "not_started"
    application.fill_error = None

    db.commit()
    db.refresh(application)

    run_in_browser_thread(
        run_prepare,
        application.id,
        current_user.id,
        job_id,
        url,
        request.resume_id,
    )

    return application


@router.post(
    "/{application_id}/fill",
    response_model=ApplicationResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def fill_approved_application(
    application_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Fill the form with the approved cover letter. Poll GET /applications/{id}."""

    application = (
        db.query(Application)
        .filter(
            Application.id == application_id,
            Application.user_id == current_user.id,
        )
        .first()
    )

    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    if (
        application.review_status != "approved"
        or not application.approved_cover_letter
    ):
        raise HTTPException(
            status_code=409,
            detail="Approve the cover letter before filling the form.",
        )

    if "running" in (application.preparation_status, application.fill_status):
        raise HTTPException(
            status_code=409,
            detail="This application is already being processed.",
        )

    application.fill_status = "running"
    application.fill_error = None

    db.commit()
    db.refresh(application)

    run_in_browser_thread(run_fill, application.id, current_user.id)

    return application
