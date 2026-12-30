from app.services.browser.answers import apply_answers

from sqlalchemy.orm import Session

from app.models.application import Application
from app.models.job import Job
from app.services.browser.browser_manager import BrowserManager
from app.services.browser.destination import resolve
from app.services.browser.candidate_data_mapper import get_candidate_data
from app.services.browser.field_matcher import match_candidate_data
from app.services.browser.form_filler import fill_application_form


class ApprovedApplicationFiller:
    """Fill an application using candidate-approved content."""

    def __init__(self, db: Session):
        self.db = db
        self.browser_manager = BrowserManager()
        self.page = None

    def fill_approved_application(
        self,
        application_id: int,
        user_id: int,
    ) -> dict:
        try:
            application = (
                self.db.query(Application)
                .filter(
                    Application.id == application_id,
                    Application.user_id == user_id,
                )
                .first()
            )

            if not application:
                raise ValueError("Application not found.")

            if application.review_status != "approved":
                raise ValueError("Application has not been approved.")

            if not application.approved_cover_letter:
                raise ValueError("Approved cover letter is missing.")

            job = (
                self.db.query(Job)
                .filter(Job.id == application.job_id)
                .first()
            )

            if not job:
                raise ValueError("Job not found.")

            self.browser_manager.start()
            application_url = application.application_url or job.job_url
            self.page, page_info = resolve(self.browser_manager, application_url)

            data = application.preparation_data or {}
            approved_url = (data.get("page") or {}).get("url")
            if approved_url and approved_url != page_info["url"]:
                raise ValueError("Application destination changed. Prepare this job again.")
            candidate_data = get_candidate_data(
                self.db,
                user_id,
                data.get("resume_id"),
            )
            if "resume_id" in data and not data["resume_id"]:
                candidate_data["resume"] = None
            if data.get("resume_id") and not candidate_data.get("resume"):
                raise ValueError("Selected resume unavailable. Prepare again.")

            mappings = []

            for form in page_info["forms"]:
                for field in form["fields"]:
                    mappings.append(
                        match_candidate_data(field, candidate_data)
                    )

            apply_answers(mappings, data.get("answers", {}))
            fill_result = fill_application_form(
                self.page,
                mappings,
                approved_cover_letter=application.approved_cover_letter,
            )

            if not any(fill_result[k] for k in ("filled", "uploaded", "selected")):
                raise ValueError("No fields were filled. Check your profile and the form URL.")
            return {
                "status": "prepared",
                "application_id": application.id,
                "page": {
                    "title": page_info["title"],
                    "url": page_info["url"],
                },
                "fill_result": fill_result,
                "submission_status": "not_submitted",
            }

        except Exception:
            self.close()
            raise

    def close(self):
        self.browser_manager.close()
        self.page = None
