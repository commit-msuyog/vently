
from playwright.sync_api import Page


def classify_field(field: dict) -> str:
    """Identify the likely purpose of a form field."""

    field_type = (field.get("type") or "").lower()
    tag = (field.get("tag") or "").lower()

    searchable_text = " ".join([
        field.get("name") or "",
        field.get("id") or "",
        field.get("placeholder") or "",
        field.get("label") or "",
    ]).lower()

    if field_type == "hidden":
        return "hidden"

    if field_type == "submit":
        return "submit"

    if field_type == "file":
        if any(word in searchable_text for word in ["resume", "cv"]):
            return "resume_upload"
        return "file_upload"

    if field_type == "email" or "email" in searchable_text:
        return "email"

    if field_type == "tel" or any(
        word in searchable_text
        for word in ["phone", "mobile", "contact number"]
    ):
        return "phone"

    if any(
        word in searchable_text
        for word in ["full name", "your name", "candidate name"]
    ):
        return "full_name"

    if "first name" in searchable_text:
        return "first_name"

    if "last name" in searchable_text:
        return "last_name"

    if any(
        word in searchable_text
        for word in ["cover letter", "why do you want"]
    ):
        return "cover_letter"

    if "linkedin" in searchable_text:
        return "linkedin"

    if any(
        word in searchable_text
        for word in ["portfolio", "personal website"]
    ):
        return "portfolio"

    if tag == "textarea":
        return "long_text"

    if tag == "select":
        return "dropdown"

    if field_type == "checkbox":
        return "checkbox"

    if field_type == "radio":
        return "radio"

    if field_type == "url":
        return "website"

    if field_type in {"text", "password", "number", "date"}:
        return "text_input"

    return "unknown"


def inspect_page(page: Page) -> dict:
    """Extract page information and classify form fields."""

    page_title = page.title()
    page_url = page.url

    page_text = page.locator("body").inner_text(timeout=10000)

    forms = page.locator("form")
    form_details = []

    for form_index in range(forms.count()):
        form = forms.nth(form_index)

        fields = form.locator("input, textarea, select")
        field_details = []

        for field_index in range(fields.count()):
            field = fields.nth(field_index)

            field_data = {
                "tag": field.evaluate(
                    "(element) => element.tagName.toLowerCase()"
                ),
                "type": field.get_attribute("type"),
                "name": field.get_attribute("name"),
                "id": field.get_attribute("id"),
                "placeholder": field.get_attribute("placeholder"),
                "required": field.get_attribute("required") is not None,
                "label": "",
                "options": [],
            }

            # Find an associated HTML label.
            field_id = field_data["id"]

            if field_id:
                label = page.locator(f'label[for="{field_id}"]')

                if label.count():
                    field_data["label"] = (
                        label.first.inner_text().strip()
                    )

            # Extract dropdown options.
            if field_data["tag"] == "select":
                field_data["options"] = field.locator(
                    "option"
                ).evaluate_all(
                    """options => options.map(option => ({
                        text: option.innerText.trim(),
                        value: option.value,
                        selected: option.selected,
                        disabled: option.disabled
                    }))"""
                )

            field_data["field_category"] = classify_field(field_data)

            field_details.append(field_data)

        form_details.append({
            "form_id": form.get_attribute("id"),
            "action": form.get_attribute("action"),
            "method": form.get_attribute("method"),
            "fields": field_details,
        })

    buttons = page.locator("button")
    button_details = []

    for index in range(buttons.count()):
        button = buttons.nth(index)

        button_details.append({
            "text": button.inner_text().strip(),
            "type": button.get_attribute("type"),
        })

    return {
        "title": page_title,
        "url": page_url,
        "page_text": page_text[:10000],
        "form_count": len(form_details),
        "forms": form_details,
        "buttons": button_details,
    }
