import re
from datetime import datetime

import requests

from app.core.config import settings
from app.services.job_sources.text_utils import html_to_text, matches_query

API_URL = "https://boards-api.greenhouse.io/v1/boards/{token}/jobs"

# the token is the last part of boards.greenhouse.io/<token>
BOARD_TOKEN = re.compile(r"^[A-Za-z0-9_-]{1,80}$")


def validate_board_token(token: str) -> str:
    token = token.strip()

    if not BOARD_TOKEN.match(token):
        raise ValueError(f"Invalid Greenhouse board token: {token!r}")

    return token


def parse_time(value: str | None) -> datetime | None:
    if not value:
        return None

    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def fetch_greenhouse_jobs(
    board_token: str,
    query: str = "",
    limit: int | None = None,
) -> list[dict]:
    """Jobs from one company's public Greenhouse board (no key needed)."""

    token = validate_board_token(board_token)

    response = requests.get(
        API_URL.format(token=token),
        params={"content": "true"},
        headers={"User-Agent": "VentlyJobAggregator/1.0"},
        timeout=30,
    )
    response.raise_for_status()

    data = response.json()
    jobs = []

    for item in data.get("jobs", []):
        title = item.get("title")
        job_url = item.get("absolute_url")

        if not title or not job_url:
            continue

        description = html_to_text(item.get("content"))

        departments = " ".join(
            department.get("name") or ""
            for department in item.get("departments") or []
            if isinstance(department, dict)
        )

        if not matches_query(query, title, description, departments):
            continue

        location = (item.get("location") or {}).get("name")

        jobs.append({
            "title": title.strip(),
            "company": item.get("company_name") or token.replace("-", " ").title(),
            "location": location,
            "description": description,
            "job_url": job_url,
            "source_platform": "Greenhouse",
            "employment_type": None,
            "posted_at": parse_time(
                item.get("first_published") or item.get("updated_at")
            ),
        })

    # newest first, then keep only the first few (each new job is analysed)
    jobs.sort(
        key=lambda job: job["posted_at"].timestamp() if job["posted_at"] else 0,
        reverse=True,
    )

    return jobs[: limit or settings.max_jobs_per_source]
