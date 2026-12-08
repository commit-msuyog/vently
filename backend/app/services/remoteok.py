
from datetime import datetime
import requests

API_URL = "https://remoteok.com/api"


def search_remoteok_jobs(query: str) -> list[dict]:
    response = requests.get(
        API_URL,
        headers={
            "User-Agent": "VentlyJobAggregator/1.0",
        },
        timeout=30,
    )
    response.raise_for_status()

    data = response.json()
    jobs = []

    # Remote OK's feed starts with a legal/attribution notice.
    for item in data:
        if not isinstance(item, dict):
            continue

        title = item.get("position")
        company = item.get("company")
        job_url = item.get("url")

        if not title or not company or not job_url:
            continue

        tags = item.get("tags", [])
        description = item.get("description") or ""

        searchable_text = (
            f"{title} {company} "
            f"{' '.join(tags)} {description}"
        ).lower()

        if query.strip().lower() not in searchable_text:
            continue

        posted_at = None
        date_value = item.get("date")

        if date_value:
            try:
                posted_at = datetime.fromisoformat(
                    date_value.replace("Z", "+00:00")
                )
            except (ValueError, AttributeError):
                posted_at = None

        jobs.append({
            "title": title,
            "company": company,
            "location": item.get("location") or "Remote",
            "description": description,
            "job_url": job_url,
            "source_platform": "Remote OK",
            "employment_type": item.get("job_type"),
            "posted_at": posted_at,
        })

    return jobs
