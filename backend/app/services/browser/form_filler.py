
from pathlib import Path

from playwright.sync_api import Page


# Vently's resume storage directory.
RESUME_DIRECTORY = (
    Path(__file__).resolve().parents[3] / "uploads" / "resumes"
).resolve()


def get_field_locator(page: Page, field: dict):
    """Find a form field using a reliable selector."""

    field_id = field.get("id")
    field_name = field.get("name")

    if field_id:
        return page.locator('[id="' + field_id + '"]')

    if field_name:
        return page.locator('[name="' + field_name + '"]')

    return None


def upload_resume(page: Page, field: dict, value: str) -> dict:
    """Upload a resume from Vently's allowed storage directory."""

    try:
        resume_path = Path(value).resolve()

        # Prevent access to files outside resume storage.
        if not resume_path.is_relative_to(RESUME_DIRECTORY):
            return {
                "status": "skipped",
                "reason": "Resume path is outside allowed storage.",
            }

        if not resume_path.is_file():
            return {
                "status": "failed",
                "reason": "Resume file does not exist.",
            }

        locator = get_field_locator(page, field)

        if locator is None or locator.count() != 1:
            return {
                "status": "skipped",
                "reason": "Resume input is missing or ambiguous.",
            }

        if not locator.is_visible() or not locator.is_enabled():
            return {
                "status": "skipped",
                "reason": "Resume input is not available.",
            }

        if field.get("type") != "file":
            return {
                "status": "skipped",
                "reason": "Field is not a file input.",
            }

        locator.set_input_files(str(resume_path))

        return {
            "status": "uploaded",
            "filename": resume_path.name,
        }

    except Exception as exc:
        return {
            "status": "failed",
            "reason": str(exc),
        }


def fill_application_form(
    page: Page,
    mappings: list[dict],
) -> dict:
    """Fill supported application fields and upload resumes."""

    results = []

    for mapping in mappings:
        field = mapping["field"]
        value = mapping.get("value")

        if not mapping.get("matched") or mapping.get("requires_review"):
            results.append({
                "field": field,
                "status": "skipped",
                "reason": "Missing value or manual review required.",
            })
            continue

        try:
            if field.get("type") == "file":
                result = upload_resume(page, field, value)

                results.append({
                    "field": field,
                    **result,
                })
                continue

            locator = get_field_locator(page, field)

            if locator is None or locator.count() != 1:
                results.append({
                    "field": field,
                    "status": "skipped",
                    "reason": "Field selector is missing or ambiguous.",
                })
                continue

            if not locator.is_visible() or not locator.is_enabled():
                results.append({
                    "field": field,
                    "status": "skipped",
                    "reason": "Field is not visible or enabled.",
                })
                continue

            locator.fill(str(value))

            results.append({
                "field": field,
                "status": "filled",
            })

        except Exception as exc:
            results.append({
                "field": field,
                "status": "failed",
                "reason": str(exc),
            })

    return {
        "total_fields": len(mappings),
        "filled": sum(r["status"] == "filled" for r in results),
        "uploaded": sum(r["status"] == "uploaded" for r in results),
        "skipped": sum(r["status"] == "skipped" for r in results),
        "failed": sum(r["status"] == "failed" for r in results),
        "results": results,
    }
