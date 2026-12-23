import pytest

from app.services.browser.page_inspector import classify_field


@pytest.mark.parametrize(
    "field, expected",
    [
        ({"type": "hidden"}, "hidden"),
        ({"type": "submit"}, "submit"),
        ({"type": "file", "label": "Upload Resume (PDF)"}, "resume_upload"),
        ({"type": "file", "name": "cv"}, "resume_upload"),
        ({"type": "file", "label": "Portfolio file"}, "file_upload"),
        ({"type": "email", "name": "candidate_email"}, "email"),
        ({"type": "text", "label": "Your Email"}, "email"),
        ({"type": "tel", "name": "phone"}, "phone"),
        ({"type": "text", "label": "Mobile number"}, "phone"),
        ({"type": "text", "label": "Full Name"}, "full_name"),
        ({"type": "text", "label": "First Name"}, "first_name"),
        ({"type": "text", "label": "Last Name"}, "last_name"),
        ({"tag": "textarea", "label": "Cover Letter"}, "cover_letter"),
        ({"tag": "textarea", "label": "Why do you want to join?"}, "cover_letter"),
        ({"type": "url", "label": "LinkedIn Profile"}, "linkedin"),
        ({"type": "url", "label": "Portfolio"}, "portfolio"),
        ({"tag": "textarea", "label": "Anything else?"}, "long_text"),
        ({"tag": "select", "label": "Years of experience"}, "dropdown"),
        ({"tag": "input", "type": "checkbox"}, "checkbox"),
        ({"tag": "input", "type": "radio"}, "radio"),
        ({"tag": "input", "type": "url", "label": "Blog"}, "website"),
        ({"tag": "input", "type": "text", "label": "Notice period"}, "text_input"),
        ({"tag": "input", "type": "range"}, "unknown"),
    ],
)
def test_field_is_classified(field, expected):
    assert classify_field(field) == expected
