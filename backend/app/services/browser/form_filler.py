
from playwright.sync_api import Page


def fill_application_form(
    page: Page,
    mappings: list[dict],
) -> dict:
    """Fill supported application fields using approved mappings."""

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

        if field.get("type") == "file":
            results.append({
                "field": field,
                "status": "skipped",
                "reason": "Resume upload requires a separate file-handling workflow.",
            })
            continue

        try:
            field_id = field.get("id")
            field_name = field.get("name")

            if field_id:
                locator = page.locator("#" + field_id)
            elif field_name:
                locator = page.locator(
                    f'[name="{field_name}"]'
                )
            else:
                results.append({
                    "field": field,
                    "status": "skipped",
                    "reason": "No reliable field selector.",
                })
                continue

            if locator.count() != 1:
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
        "skipped": sum(r["status"] == "skipped" for r in results),
        "failed": sum(r["status"] == "failed" for r in results),
        "results": results,
    }
