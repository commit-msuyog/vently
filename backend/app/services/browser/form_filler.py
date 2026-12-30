
from pathlib import Path

from playwright.sync_api import Page


RESUME_DIRECTORY = (
    Path(__file__).resolve().parents[3] / "uploads" / "resumes"
).resolve()


def get_field_locator(page: Page, field: dict):
    """Find a form field using its ID or name."""

    if field.get("token"):
        return page.locator(f'[data-vently-field="{field["token"]}"]')
    field_id = field.get("id")
    field_name = field.get("name")

    if field_id:
        return page.locator('[id="' + field_id + '"]')

    if field_name:
        return page.locator('[name="' + field_name + '"]')

    return None


def upload_resume(page: Page, field: dict, value: str) -> dict:
    """Upload a resume from Vently's resume storage directory."""

    try:
        resume_path = Path(value).resolve()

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

        if not locator.is_enabled():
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
            "reason": "The form did not accept this field.",
        }


def select_dropdown_option(page: Page, field: dict, value: str) -> dict:
    """Select a dropdown option using an exact value or label match."""

    try:
        locator = get_field_locator(page, field)

        if locator is None or locator.count() != 1:
            return {
                "status": "skipped",
                "reason": "Dropdown is missing or ambiguous.",
            }

        if not locator.is_visible() or not locator.is_enabled():
            return {
                "status": "skipped",
                "reason": "Dropdown is not available.",
            }

        options = field.get("options", [])

        matching_options = [
            option for option in options
            if (
                option.get("value", "").strip().lower() == str(value).strip().lower()
                or option.get("text", "").strip().lower() == str(value).strip().lower()
            )
            and not option.get("disabled", False)
            and option.get("value", "") != ""
        ]

        if len(matching_options) != 1:
            return {
                "status": "skipped",
                "reason": "No unique matching dropdown option.",
            }

        selected_option = matching_options[0]

        locator.select_option(value=selected_option["value"])

        return {
            "status": "selected",
            "selected_text": selected_option["text"],
            "selected_value": selected_option["value"],
        }

    except Exception as exc:
        return {
            "status": "failed",
            "reason": "The form did not accept this field.",
        }



def fill_application_form(
    page: Page,
    mappings: list[dict],
    approved_cover_letter: str | None = None,
) -> dict:
    """Fill supported fields and upload resumes."""

    results = []

    for mapping in mappings:
        field = mapping["field"]
        value = mapping.get("value")
        field_category = mapping.get("candidate_key")

        # Cover letter is filled only after explicit approval.
        if field_category == "cover_letter":
            if not approved_cover_letter:
                results.append({
                    "field": field,
                    "status": "skipped",
                    "reason": "Cover letter approval required.",
                })
                continue

            value = approved_cover_letter

        elif field_category in {
            "manual_review",
            "checkbox_review",
            "radio_review",
        }:
            results.append({
                "field": field,
                "status": "skipped",
                "reason": "Manual review required.",
            })
            continue

        elif not mapping.get("matched") or mapping.get("requires_review"):
            results.append({
                "field": field,
                "status": "skipped",
                "reason": "Missing value or manual review required.",
            })
            continue

        if field.get("type") == "file":
            result = upload_resume(page, field, value)
            results.append({"field": field, **result})
            continue

        if field.get("tag") == "select":
            result = select_dropdown_option(page, field, value)
            results.append({"field": field, **result})
            continue

        try:
            locator = get_field_locator(page, field)

            if locator is None or locator.count() != 1:
                results.append({
                    "field": field,
                    "status": "skipped",
                    "reason": "Field is missing or ambiguous.",
                })
                continue

            if not locator.is_visible() or not locator.is_enabled():
                results.append({
                    "field": field,
                    "status": "skipped",
                    "reason": "Field is not available.",
                })
                continue

            locator.fill(str(value), timeout=3500)
            if locator.input_value() != str(value):
                raise ValueError("The form changed the value. Check this field.")

            results.append({
                "field": field,
                "status": "filled",
            })

        except Exception as exc:
            results.append({
                "field": field,
                "status": "failed",
                "reason": "The form did not accept this field.",
            })

    return {
        "total_fields": len(mappings),
        "filled": sum(r["status"] == "filled" for r in results),
        "uploaded": sum(r["status"] == "uploaded" for r in results),
        "selected": sum(r["status"] == "selected" for r in results),
        "skipped": sum(r["status"] == "skipped" for r in results),
        "failed": sum(r["status"] == "failed" for r in results),
        "results": results,
    }
