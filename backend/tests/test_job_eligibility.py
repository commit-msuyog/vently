import pytest

from app.services.job_eligibility import (
    check_eligibility,
    check_preferences,
    extract_batch_mentions,
    normalize_employment_type,
    title_matches_role,
)


def years_of(text):
    return [(sorted(m["years"]), m["mode"]) for m in extract_batch_mentions(text)]


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Open to the 2025 batch", [([2025], "exact")]),
        ("Batch of 2026 students", [([2026], "exact")]),
        ("Class of 2026", [([2026], "exact")]),
        ("2025/2026 passouts only", [([2025, 2026], "exact")]),
        ("2025 and 2026 batch", [([2025, 2026], "exact")]),
        ("Graduating in 2025 or 2026", [([2025, 2026], "exact")]),
        ("Graduation year: 2027", [([2027], "exact")]),
        ("2026 batch or later", [([2026], "later")]),
        ("2026 graduates and above", [([2026], "later")]),
        ("2024 batch and earlier", [([2024], "earlier")]),
    ],
)
def test_batch_phrases_are_found(text, expected):
    found = years_of(text)

    assert found
    assert found[0] == expected[0]


@pytest.mark.parametrize(
    "text",
    [
        "",
        None,
        "We have shipped since 2019 and use batch processing in Python",
        "Founded in 2020. Graduates with strong skills welcome",
        "Experience with batch jobs",
        "Apply before 2026",
    ],
)
def test_normal_text_has_no_batch(text):
    assert extract_batch_mentions(text) == []


def eligible(year=2027, months=0, minimum=None, text=""):
    return check_eligibility(
        graduation_year=year,
        total_professional_months=months,
        minimum_experience_years=minimum,
        job_text=text,
    )


def test_fresher_is_eligible_for_entry_level():
    result = eligible(minimum=0)

    assert result == {
        "eligible": True,
        "ineligible_reasons": [],
        "eligibility_warnings": [],
    }


def test_unknown_experience_requirement_does_not_block():
    assert eligible(minimum=None)["eligible"] is True


def test_experience_gate_and_tolerance():
    assert eligible(months=0, minimum=2)["eligible"] is False
    assert eligible(months=0, minimum=1)["eligible"] is False
    # 6 months short of 1 year is fine, 7 is not
    assert eligible(months=6, minimum=1)["eligible"] is True
    assert eligible(months=5, minimum=1)["eligible"] is False
    assert eligible(months=24, minimum=2)["eligible"] is True


def test_experience_reason_is_readable():
    reason = eligible(months=6, minimum=3)["ineligible_reasons"][0]

    assert reason == "Needs 3 year(s) of experience; you have 0.5."


def test_wrong_batch_is_blocked():
    result = eligible(year=2027, text="Hiring the 2025 batch")

    assert result["eligible"] is False
    assert result["ineligible_reasons"] == [
        "Listed for the 2025 batch; you graduate in 2027."
    ]


def test_matching_batch_is_allowed():
    assert eligible(year=2027, text="2026 and 2027 batch")["eligible"] is True
    assert eligible(year=2027, text="2026 batch or later")["eligible"] is True
    assert eligible(year=2025, text="2026 batch or later")["eligible"] is False
    assert eligible(year=2023, text="2024 batch and earlier")["eligible"] is True


def test_any_matching_batch_mention_is_enough():
    text = "2025 batch is closed. 2027 batch can apply."

    assert eligible(year=2027, text=text)["eligible"] is True


def test_unknown_graduation_year_warns_instead_of_blocking():
    result = eligible(year=None, text="2025 batch")

    assert result["eligible"] is True
    assert len(result["eligibility_warnings"]) == 1


def test_reasons_add_up():
    result = eligible(year=2027, months=0, minimum=3, text="2025 batch")

    assert len(result["ineligible_reasons"]) == 2


@pytest.mark.parametrize(
    "value, title, expected",
    [
        ("Full Time", "", "full_time"),
        ("full-time", "", "full_time"),
        ("Part Time", "", "part_time"),
        ("Internship", "", "internship"),
        ("Intern", "", "internship"),
        ("Contractor", "", "contract"),
        ("Freelance", "", "contract"),
        (None, "AI Intern", "internship"),
        (None, "AI Engineer", None),
        ("Something odd", "", None),
    ],
)
def test_employment_type_is_normalized(value, title, expected):
    assert normalize_employment_type(value, title) == expected


def prefs(**overrides):
    base = dict(
        preferred_employment_types=[],
        preferred_locations=[],
        desired_roles=[],
        job_title="AI Intern",
        employment_type="Internship",
        job_location="Delhi, India",
    )
    return check_preferences(**{**base, **overrides})


def test_no_preferences_means_everything_matches():
    assert prefs()["matches_preferences"] is True


def test_employment_type_preference():
    assert prefs(preferred_employment_types=["internship"])["matches_preferences"]
    result = prefs(preferred_employment_types=["full_time"])

    assert result["matches_preferences"] is False
    assert "internship" in result["preference_reasons"][0]


def test_unknown_employment_type_never_blocks():
    result = prefs(
        preferred_employment_types=["internship"],
        employment_type=None,
        job_title="Software Engineer",
    )

    assert result["matches_preferences"] is True


def test_location_preference():
    assert prefs(preferred_locations=["Delhi"])["matches_preferences"]
    assert prefs(preferred_locations=["New Delhi"])["matches_preferences"]
    assert prefs(preferred_locations=["India"])["matches_preferences"]
    assert prefs(preferred_locations=["Delhi NCR"])["matches_preferences"]
    assert not prefs(preferred_locations=["Pune"])["matches_preferences"]


def test_remote_and_unknown_locations_pass():
    assert prefs(preferred_locations=["Pune"], job_location="Remote")["matches_preferences"]
    assert prefs(
        preferred_locations=["Pune"],
        job_location="Worldwide",
    )["matches_preferences"]
    assert prefs(
        preferred_locations=["Pune"],
        job_location="Hybrid",
        work_arrangement="remote",
    )["matches_preferences"]
    assert prefs(preferred_locations=["Pune"], job_location=None)["matches_preferences"]


@pytest.mark.parametrize(
    "title, role, expected",
    [
        ("AI Intern", "ai intern", True),
        ("Machine Learning Intern (Remote)", "Machine Learning Intern", True),
        ("Senior Data Scientist", "data scientist", True),
        ("Data Analyst", "data scientist", False),
        ("AI Engineer", "ai intern", False),
        ("C++ Developer", "c++ developer", True),
        ("", "ai", False),
    ],
)
def test_title_must_contain_every_word_of_the_role(title, role, expected):
    assert title_matches_role(title, role) is expected


def test_desired_roles_preference():
    assert prefs(desired_roles=["Data Scientist", "AI Intern"])["matches_preferences"]

    result = prefs(desired_roles=["Data Scientist"])

    assert result["matches_preferences"] is False
    assert result["preference_reasons"] == [
        "Job title does not match your desired roles."
    ]
