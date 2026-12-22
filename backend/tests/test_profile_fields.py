import pytest

from app.services.browser.candidate_data_mapper import get_candidate_data


PROFILE = "/api/v1/profile/"
ME = "/api/v1/profile/me"


def create_profile(client, headers, **extra):
    return client.post(PROFILE, json=extra, headers=headers)


def test_new_fields_default_to_empty(client, auth_headers):
    response = create_profile(client, auth_headers)

    assert response.status_code == 201
    body = response.json()
    assert body["linkedin_url"] is None
    assert body["github_url"] is None
    assert body["portfolio_url"] is None
    assert body["graduation_year"] is None
    assert body["desired_roles"] == []
    assert body["preferred_locations"] == []
    assert body["preferred_employment_types"] == []


def test_links_and_preferences_are_saved_and_cleaned(client, auth_headers):
    response = create_profile(
        client,
        auth_headers,
        linkedin_url="  linkedin.com/in/suyog  ",
        github_url="https://github.com/suyog",
        portfolio_url="",
        graduation_year=2027,
        desired_roles=["AI Intern", " ai intern ", "Data Scientist", ""],
        preferred_locations=["Delhi", "Remote", "delhi"],
        preferred_employment_types=["internship", "full_time"],
    )

    assert response.status_code == 201
    body = response.json()
    assert body["linkedin_url"] == "https://linkedin.com/in/suyog"
    assert body["github_url"] == "https://github.com/suyog"
    assert body["portfolio_url"] is None
    assert body["graduation_year"] == 2027
    assert body["desired_roles"] == ["AI Intern", "Data Scientist"]
    assert body["preferred_locations"] == ["Delhi", "Remote"]
    assert body["preferred_employment_types"] == ["internship", "full_time"]


@pytest.mark.parametrize(
    "field, value",
    [
        ("github_url", "not a url"),
        ("linkedin_url", "ftp://linkedin.com/in/x"),
        ("portfolio_url", "javascript:alert(1)"),
        ("portfolio_url", "https://localhost"),
        ("github_url", "https://github.com/" + "x" * 500),
        ("graduation_year", 1989),
        ("graduation_year", 2101),
        ("preferred_employment_types", ["intern"]),
    ],
)
def test_invalid_values_are_rejected(client, auth_headers, field, value):
    response = create_profile(client, auth_headers, **{field: value})

    assert response.status_code == 422


def test_profile_can_be_updated(client, auth_headers):
    create_profile(client, auth_headers, github_url="https://github.com/old")

    response = client.patch(
        ME,
        json={
            "github_url": "github.com/new",
            "graduation_year": 2026,
            "desired_roles": ["ML Intern"],
        },
        headers=auth_headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["github_url"] == "https://github.com/new"
    assert body["graduation_year"] == 2026
    assert body["desired_roles"] == ["ML Intern"]


def test_links_can_be_cleared(client, auth_headers):
    create_profile(client, auth_headers, github_url="https://github.com/me")

    response = client.patch(ME, json={"github_url": None}, headers=auth_headers)

    assert response.status_code == 200
    assert response.json()["github_url"] is None


@pytest.mark.parametrize(
    "field",
    ["desired_roles", "preferred_locations", "preferred_employment_types"],
)
def test_list_fields_cannot_be_null(client, auth_headers, field):
    create_profile(client, auth_headers)

    response = client.patch(ME, json={field: None}, headers=auth_headers)

    assert response.status_code == 422


def test_update_leaves_other_fields_alone(client, auth_headers):
    create_profile(
        client,
        auth_headers,
        github_url="https://github.com/me",
        desired_roles=["AI Intern"],
        location="Delhi",
    )

    client.patch(ME, json={"graduation_year": 2027}, headers=auth_headers)
    body = client.get(ME, headers=auth_headers).json()

    assert body["github_url"] == "https://github.com/me"
    assert body["desired_roles"] == ["AI Intern"]
    assert body["location"] == "Delhi"
    assert body["graduation_year"] == 2027


def test_profile_with_dated_experience_still_works(client, auth_headers):
    response = create_profile(
        client,
        auth_headers,
        experience=[
            {
                "company": "Acme",
                "job_title": "Intern",
                "experience_type": "internship",
                "start_date": "2026-06-01",
                "end_date": "2026-08-01",
            }
        ],
    )

    assert response.status_code == 201
    assert response.json()["experience"][0]["start_date"] == "2026-06-01"


def test_experience_with_dates_can_be_updated(client, auth_headers):
    create_profile(client, auth_headers)

    response = client.patch(
        ME,
        json={
            "experience": [
                {
                    "job_title": "Engineer",
                    "experience_type": "full_time",
                    "start_date": "2025-01-01",
                }
            ]
        },
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["experience"][0]["start_date"] == "2025-01-01"


def test_candidate_data_includes_links_and_year(
    client, auth_headers, db_session
):
    create_profile(
        client,
        auth_headers,
        linkedin_url="https://linkedin.com/in/me",
        github_url="https://github.com/me",
        portfolio_url="https://me.dev",
        graduation_year=2027,
    )
    user_id = client.get("/api/v1/users/me", headers=auth_headers).json()["id"]

    data = get_candidate_data(db_session, user_id)

    assert data["linkedin_url"] == "https://linkedin.com/in/me"
    assert data["github_url"] == "https://github.com/me"
    assert data["portfolio_url"] == "https://me.dev"
    assert data["graduation_year"] == 2027


def test_candidate_data_without_profile_has_empty_fields(
    client, auth_headers, db_session
):
    user_id = client.get("/api/v1/users/me", headers=auth_headers).json()["id"]

    data = get_candidate_data(db_session, user_id)

    assert data["github_url"] is None
    assert data["graduation_year"] is None
