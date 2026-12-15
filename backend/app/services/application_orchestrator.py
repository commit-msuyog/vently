
from sqlalchemy.orm import Session

from app.services.browser.browser_manager import BrowserManager
from app.services.browser.page_inspector import inspect_page
from app.services.browser.candidate_data_mapper import get_candidate_data
from app.services.browser.field_matcher import match_candidate_data
from app.services.browser.form_filler import fill_application_form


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
        resume_id: int | None = None,
    ) -> dict:
        """Inspect an application page and prepare it for candidate review."""

        try:
            # 1. Start browser and open application page.
            self.browser_manager.start()
            self.page = self.browser_manager.open_page(url)

            # 2. Inspect application page.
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

            # 4. Match detected fields with candidate information.
            mappings = []

            for form in page_info["forms"]:
                for field in form["fields"]:
                    mapping = match_candidate_data(
                        field,
                        candidate_data,
                    )
                    print(
                        "FIELD:", field.get("name"),
                        "| CATEGORY:", field.get("field_category"),
                        "| MATCH:", mapping["candidate_key"],
                        "| VALUE:", mapping["value"],
                        "| REVIEW:", mapping["requires_review"],
                    )
                    mappings.append(mapping)

            # 5. Fill supported application fields.
            fill_result = fill_application_form(
                self.page,
                mappings,
            )

            # 6. Identify fields requiring candidate review.
            review_fields = [
                {
                    "field": mapping["field"],
                    "candidate_key": mapping["candidate_key"],
                    "reason": (
                        "No matching candidate information."
                        if not mapping["matched"]
                        else "Manual review required."
                    ),
                }
                for mapping in mappings
                if mapping["requires_review"]
            ]

            # 7. Return preparation report.
            return {
                "status": "prepared",
                "message": "Application prepared for candidate review.",
                "page": {
                    "title": page_info["title"],
                    "url": page_info["url"],
                },
                "forms_detected": page_info["form_count"],
                "total_fields_detected": len(mappings),
                "mappings": mappings,
                "fill_result": fill_result,
                "review_required": len(review_fields),
                "review_fields": review_fields,
                "submission_status": "not_submitted",
            }

        except Exception:
            self.close()
            raise

    def close(self):
        """Close browser resources after review."""

        self.browser_manager.close()
        self.page = None
