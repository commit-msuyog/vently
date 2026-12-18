from sqlalchemy.orm import Session

from app.models.job import Job
from app.services.browser.browser_manager import BrowserManager
from app.services.browser.page_inspector import inspect_page
from app.services.browser.candidate_data_mapper import get_candidate_data
from app.services.browser.field_matcher import match_candidate_data
from app.services.browser.form_filler import fill_application_form
from app.services.cover_letter_generator import generate_cover_letter
from app.models.application import Application


class ApplicationOrchestrator:
    """Coordinate browser-based application preparation."""

    def __init__(self, db: Session):
        self.db = db
        self.browser_manager = BrowserManager()
        self.page = None

    def prepare_application(
        self,
        url: str,
        user_id: int,
        job_id: int,
        resume_id: int | None = None,
    ) -> dict:
        """Inspect an application page and prepare it for candidate review."""

        try:
            # 1. Retrieve job details.
            job = self.db.query(Job).filter(Job.id == job_id).first()

            if not job:
                raise ValueError("Job not found.")

            if not job.description:
                raise ValueError("Job description is unavailable.")

            # 2. Start browser and inspect application page.
            self.browser_manager.start()
            self.page = self.browser_manager.open_page(url)

            page_info = inspect_page(self.page)

            if page_info["form_count"] == 0:
                return {
                    "status": "review_required",
                    "message": "No application forms detected.",
                    "page": {
                        "title": page_info["title"],
                        "url": page_info["url"],
                    },
                    "forms_detected": 0,
                    "mappings": [],
                    "fill_result": None,
                    "requires_review": True,
                }

            # 3. Retrieve candidate information.
            candidate_data = get_candidate_data(
                self.db,
                user_id,
                resume_id,
            )

            # 4. Generate cover letter for candidate review.
            candidate_info = {
                "full_name": candidate_data.get("full_name"),
                "summary": candidate_data.get("summary"),
                "skills": candidate_data.get("skills", []),
                "experience": candidate_data.get("experience", []),
                "education": candidate_data.get("education", []),
            }

            cover_letter = generate_cover_letter(
                candidate_data=candidate_info,
                job_title=job.title,
                job_description=job.description,
            )

            # 5. Match detected application fields.
            mappings = []

            for form in page_info["forms"]:
                for field in form["fields"]:
                    mapping = match_candidate_data(
                        field,
                        candidate_data,
                    )

                    # Keep generated cover letter pending approval.
                    if mapping["candidate_key"] == "cover_letter":
                        mapping["value"] = None
                        mapping["matched"] = False
                        mapping["requires_review"] = True

                    mappings.append(mapping)

            # 6. Fill other supported fields.
            fill_result = fill_application_form(
                self.page,
                mappings,
                approved_cover_letter=None,
            )

            # 7. Identify fields requiring review.
            review_fields = [
                {
                    "field": mapping["field"],
                    "candidate_key": mapping["candidate_key"],
                    "reason": (
                        "Generated cover letter requires candidate approval."
                        if mapping["candidate_key"] == "cover_letter"
                        else (
                            "No matching candidate information."
                            if not mapping["matched"]
                            else "Manual review required."
                        )
                    ),
                }
                for mapping in mappings
                if mapping["requires_review"]
            ]
            # 8. Save preparation results in the database.
            application = (
                self.db.query(Application)
                .filter(
                    Application.user_id == user_id,
                    Application.job_id == job_id,
                )
                .first()
            )

            if application is None:
                application = Application(
                    user_id=user_id,
                    job_id=job_id,
                    status="saved",
                )
                self.db.add(application)

            application.application_url = url
            application.generated_cover_letter = cover_letter
            application.approved_cover_letter = None
            application.review_status = "pending_review"
            application.reviewed_at = None

            application.preparation_data = {
                "page": {
                    "title": page_info["title"],
                    "url": page_info["url"],
                },
                "forms_detected": page_info["form_count"],
                "total_fields_detected": len(mappings),
                "fill_result": fill_result,
                "review_fields": review_fields,
            }

            self.db.commit()
            self.db.refresh(application)

            # 9. Return preparation report.
            return {
                "status": "prepared",
                "message": "Application prepared for candidate review.",
                "page": {
                    "title": page_info["title"],
                    "url": page_info["url"],
                },
                "job": {
                    "id": job.id,
                    "title": job.title,
                    "company": job.company,
                },
                "forms_detected": page_info["form_count"],
                "total_fields_detected": len(mappings),
                "mappings": mappings,
                "fill_result": fill_result,
                "cover_letter": {
                    "content": cover_letter,
                    "status": "pending_approval",
                },
                "review_required": len(review_fields),
                "review_fields": review_fields,
                "submission_status": "not_submitted",
                "application_id": application.id,
            }

        except Exception:
            self.close()
            raise

    def close(self):
        """Close browser resources after review."""
        self.browser_manager.close()
        self.page = None
