
from datetime import datetime, timezone

import requests


API_URL = "https://himalayas.app/jobs/api/search"


def search_himalayas_jobs(
    query: str,
    country: str = "IN",
) -> list[dict]:
    response = requests.get(
        API_URL,
        params={
            "q": query,
            "country": country,
            "sort": "recent",
        },
        timeout=30,
    )

    response.raise_for_status()

    data = response.json()
    jobs = []

    for item in data.get("jobs", []):
        application_link = item.get("applicationLink")

        if not application_link:
            continue

        pub_date = item.get("pubDate")

        posted_at = (
            datetime.fromtimestamp(
                pub_date,
                tz=timezone.utc,
            )
            if pub_date
            else None
        )

        locations = item.get("locationRestrictions", [])

        jobs.append(
            {
                "title": item.get("title", "Unknown title"),
                "company": item.get("companyName", "Unknown company"),
                "location": ", ".join(locations) or "Remote / worldwide",
                "description": item.get("description"),
                "job_url": application_link,
                "source_platform": "Himalayas",
                "employment_type": item.get("employmentType"),
                "posted_at": posted_at,
            }
        )

    return jobs
