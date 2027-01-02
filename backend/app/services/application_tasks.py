import logging

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.application import Application
from app.services.application_orchestrator import ApplicationOrchestrator
from app.services.approved_application_filler import ApprovedApplicationFiller
from app.services.browser.worker import keep_session_open

logger = logging.getLogger(__name__)

GENERIC_ERROR = "Something went wrong. Check the server logs."


def _error_message(exc: Exception) -> str:
    # ValueError messages are written by us, so they are safe to show
    if isinstance(exc, ValueError):
        return str(exc)[:300]

    return GENERIC_ERROR


def _load(db, application_id: int) -> Application | None:
    return (
        db.query(Application)
        .filter(Application.id == application_id)
        .first()
    )


def run_prepare(
    application_id: int,
    user_id: int,
    job_id: int,
    url: str,
    resume_id: int | None = None,
    auto_fill: bool = False,
    browser_capture: dict | None = None,
):
    """Background task: inspect the page and prepare the application."""

    db = SessionLocal()
    orchestrator = ApplicationOrchestrator(db)
    proceed = False

    try:
        result = orchestrator.prepare_application(
            url=url,
            user_id=user_id,
            job_id=job_id,
            resume_id=resume_id,
            **({"browser_capture": browser_capture} if browser_capture else {}),
        )

        application = _load(db, application_id)

        if result["status"] == "prepared":
            application.preparation_status = "prepared"
            application.preparation_error = None
            if auto_fill and application.generated_cover_letter:
                from datetime import datetime, timezone
                application.approved_cover_letter = application.generated_cover_letter
                application.review_status = "approved"
                application.reviewed_at = datetime.now(timezone.utc)
                application.fill_status = "running"
        else:
            application.preparation_status = "failed"
            application.preparation_error = (
                result.get("message") or "Could not prepare this application."
            )

        db.commit()
        proceed = auto_fill and result["status"] == "prepared" and application.fill_status == "running"

    except Exception as exc:
        logger.exception("Preparing application %s failed.", application_id)
        db.rollback()

        application = _load(db, application_id)

        if application is not None:
            application.preparation_status = "failed"
            application.preparation_error = _error_message(exc)
            db.commit()

    finally:
        # prepare is a dry run, the browser is always closed
        orchestrator.close()
        db.close()

    if proceed:
        run_fill(application_id, user_id)


def run_fill(application_id: int, user_id: int):
    """Background task: fill the form using the approved cover letter."""

    db = SessionLocal()
    filler = ApprovedApplicationFiller(db)
    keep_open = False

    try:
        result = filler.fill_approved_application(application_id, user_id)

        application = _load(db, application_id)
        application.fill_status = "filled"
        application.fill_error = None

        data = dict(application.preparation_data or {})
        data["headless"] = settings.playwright_headless
        data["approved_fill_result"] = result["fill_result"]
        application.preparation_data = data

        db.commit()

        # with a visible browser the user reviews the form and submits it
        # by hand, so the window stays open
        keep_open = not settings.playwright_headless

    except Exception as exc:
        logger.exception("Filling application %s failed.", application_id)
        db.rollback()

        application = _load(db, application_id)

        if application is not None:
            application.fill_status = "failed"
            application.fill_error = _error_message(exc)
            db.commit()

    finally:
        if keep_open:
            keep_session_open(filler)
        else:
            filler.close()

        db.close()


def reset_interrupted_tasks():
    """After a restart, tasks still marked running will never finish."""

    db = SessionLocal()

    try:
        message = "Interrupted by a server restart. Please try again."

        for status_col, error_col in (
            (Application.preparation_status, Application.preparation_error),
            (Application.fill_status, Application.fill_error),
        ):
            db.query(Application).filter(status_col == "running").update(
                {status_col: "failed", error_col: message},
                synchronize_session=False,
            )

        db.commit()

    finally:
        db.close()
