import re
from datetime import datetime, timezone

import requests

from app.core.config import settings
from app.services.job_sources.text_utils import html_to_text, matches_query

# companies on Lever's EU instance use the second host
HOSTS = ("https://api.lever.co", "https://api.eu.lever.co")

# the site is the last part of jobs.lever.co/<site>
SITE_NAME = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")


def validate_site_name(site: str) -> str:
    site = site.strip()

    if not SITE_NAME.match(site):
        raise ValueError(f"Invalid Lever site name: {site!r}")

    return site


def build_description(posting: dict) -> str:
    parts = [
        posting.get("descriptionPlain")
        or html_to_text(posting.get("description"))
    ]

    for section in posting.get("lists") or []:
        if isinstance(section, dict):
            parts.append(section.get("text") or "")
            parts.append(html_to_text(section.get("content")))

    parts.append(
        posting.get("additionalPlain") or html_to_text(posting.get("additional"))
    )

    return "\n\n".join(part for part in parts if part)


def build_location(posting: dict) -> str | None:
    location = (posting.get("categories") or {}).get("location")
    remote = (posting.get("workplaceType") or "").lower() == "remote"

    if remote and "remote" not in (location or "").lower():
        return f"{location} (Remote)" if location else "Remote"

    return location


def parse_created_at(value) -> datetime | None:
    # epoch milliseconds
    if not isinstance(value, (int, float)):
        return None

    try:
        return datetime.fromtimestamp(value / 1000, tz=timezone.utc)
    except (OverflowError, OSError, ValueError):
        return None


def fetch_lever_jobs(
    site: str,
    query: str = "",
    limit: int | None = None,
) -> list[dict]:
    """Jobs from one company's public Lever postings (no key needed)."""

    site = validate_site_name(site)
    postings = None

    for host in HOSTS:
        response = requests.get(
            f"{host}/v0/postings/{site}",
            params={"mode": "json"},
            headers={"User-Agent": "VentlyJobAggregator/1.0"},
            timeout=30,
        )

        if response.status_code == 404:
            continue

        response.raise_for_status()
        postings = response.json()
        break

    if postings is None:
        raise ValueError(f"Lever site {site!r} was not found.")

    if not isinstance(postings, list):
        raise ValueError("Unexpected response from Lever.")

    jobs = []

    for posting in postings:
        if not isinstance(posting, dict):
            continue

        title = posting.get("text")
        job_url = posting.get("hostedUrl") or posting.get("applyUrl")

        if not title or not job_url:
            continue

        categories = posting.get("categories") or {}
        description = build_description(posting)

        if not matches_query(
            query,
            title,
            description,
            categories.get("team"),
            categories.get("department"),
        ):
            continue

        jobs.append({
            "title": title.strip(),
            "company": site.replace("-", " ").replace("_", " ").title(),
            "location": build_location(posting),
            "description": description,
            "job_url": job_url,
            "source_platform": "Lever",
            "employment_type": categories.get("commitment"),
            "posted_at": parse_created_at(posting.get("createdAt")),
        })

    jobs.sort(
        key=lambda job: job["posted_at"].timestamp() if job["posted_at"] else 0,
        reverse=True,
    )

    return jobs[: limit or settings.max_jobs_per_source]
