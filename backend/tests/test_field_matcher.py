import pytest

from app.services.browser.field_matcher import (
    identify_field,
    match_candidate_data,
)


CANDIDATE = {
    "full_name": "Suyog Verma",
    "email": "suyog@example.com",
    "phone": "9876543210",
    "location": "Delhi",
    "linkedin_url": "https://linkedin.com/in/suyog",
    "github_url": "https://github.com/suyog",
    "portfolio_url": "https://suyog.dev",
    "graduation_year": 2027,
    "resume": {"storage_path": "uploads/resumes/cv.pdf"},
}


def text_field(label, **extra):
    return {"tag": "input", "type": "text", "label": label, **extra}


def match(field, candidate=CANDIDATE):
    return match_candidate_data(field, candidate)


@pytest.mark.parametrize(
    "label, key, value",
    [
        ("LinkedIn Profile", "linkedin", "https://linkedin.com/in/suyog"),
        ("GitHub URL", "github", "https://github.com/suyog"),
        ("Portfolio", "portfolio", "https://suyog.dev"),
        ("Personal Website", "portfolio", "https://suyog.dev"),
        ("Graduation Year", "graduation_year", "2027"),
        ("Year of passing", "graduation_year", "2027"),
        ("Passing Year", "graduation_year", "2027"),
    ],
)
def test_links_and_graduation_year_are_filled(label, key, value):
    result = match(text_field(label))

    assert result["candidate_key"] == key
    assert result["value"] == value
    assert result["matched"] is True
    assert result["requires_review"] is False


def test_field_name_is_used_when_there_is_no_label():
    field = {"tag": "input", "type": "url", "name": "github_link"}

    assert match(field)["value"] == "https://github.com/suyog"


def test_missing_link_needs_review():
    candidate = {**CANDIDATE, "github_url": None}
    result = match(text_field("GitHub"), candidate)

    assert result["candidate_key"] == "github"
    assert result["value"] is None
    assert result["requires_review"] is True


def test_missing_graduation_year_needs_review():
    candidate = {**CANDIDATE, "graduation_year": None}
    result = match(text_field("Graduation Year"), candidate)

    assert result["value"] is None
    assert result["requires_review"] is True


def test_graduation_year_dropdown_gets_the_year_as_text():
    field = {
        "tag": "select",
        "type": "select-one",
        "field_category": "dropdown",
        "label": "Graduation Year",
        "options": [{"value": "2026", "text": "2026"}, {"value": "2027", "text": "2027"}],
    }

    assert match(field)["value"] == "2027"


@pytest.mark.parametrize("field_type", ["date", "month"])
def test_graduation_date_fields_are_not_filled_with_a_year(field_type):
    field = text_field("Graduation Year", type=field_type)

    assert identify_field(field) == "manual_review"


def test_graduation_without_year_is_left_for_review():
    assert identify_field(text_field("Graduation date")) == "manual_review"


def test_github_is_not_taken_for_portfolio():
    assert identify_field(text_field("GitHub / Portfolio")) == "github"


def test_existing_fields_still_work():
    email = {"tag": "input", "type": "email", "name": "candidate_email", "field_category": "email"}
    phone = {"tag": "input", "type": "tel", "name": "phone", "field_category": "phone"}

    assert match(email)["value"] == "suyog@example.com"
    assert match(phone)["value"] == "9876543210"
    assert match(text_field("First Name"))["value"] == "Suyog"
    assert match(text_field("Last Name"))["value"] == "Verma"
    assert match(text_field("City"))["value"] == "Delhi"
