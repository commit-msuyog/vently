from sqlalchemy.orm import Session

from app.models.job import Job
from app.services.browser.browser_manager import BrowserManager
from app.services.browser.destination import application_form, resolve
from app.services.browser.page_inspector import classify_field
from app.services.browser.candidate_data_mapper import get_candidate_data
from app.services.browser.field_matcher import match_candidate_data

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
        browser_capture: dict | None = None,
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
            if browser_capture:
                fields = browser_capture["fields"]
                for slot, field in enumerate(fields):
                    field.update(slot=slot, options=[], field_category=classify_field(field))
                form = {"fields": fields}
                if not application_form(form):
                    raise ValueError("Open the application after signing in, then scan again.")
                page_info = {"title": job.title, "url": url, "forms": [form], "form_count": 1}
            else:
                self.browser_manager.start()
                self.page, page_info = resolve(self.browser_manager, url)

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

            # Estimate coverage without sending personal information or files.
            available = sum(not m["requires_review"] for m in mappings)
            fill_result = {
                "total_fields": len(mappings), "filled": available,
                "skipped": len(mappings) - available, "preview": True,
            }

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

            application.application_url = url if browser_capture else self.browser_manager.context.pages[0].url
            application.generated_cover_letter = cover_letter
            application.approved_cover_letter = None
            application.review_status = "pending_review"
            application.reviewed_at = None

            application.preparation_data = {
                "resume_id": (candidate_data.get("resume") or {}).get("id"),
                **({"capture_id": browser_capture["capture_id"]} if browser_capture else {}),
                "browser_fields": [{key: m["field"].get(key) for key in ("id", "name", "tag", "type", "label", "placeholder", "field_category", "options", "slot")} for m in mappings],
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
