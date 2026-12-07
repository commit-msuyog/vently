
from sqlalchemy.orm import Session

from app.models.job import Job
from app.services.job_sources.himalayas import (
    search_himalayas_jobs,
)


def discover_jobs(
    db: Session,
    query: str,
    country: str = "IN",
) -> dict:
    fetched_jobs = search_himalayas_jobs(
        query=query,
        country=country,
    )

    saved_count = 0

    for job_data in fetched_jobs:
        existing_job = (
            db.query(Job)
            .filter(Job.job_url == job_data["job_url"])
            .first()
        )

        if existing_job:
            continue

        job = Job(**job_data)

        db.add(job)
        saved_count += 1

    db.commit()

    return {
        "source": "Himalayas",
        "fetched_count": len(fetched_jobs),
        "saved_count": saved_count,
    }
