
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.job import Job
from app.services.job_analyzer import analyze_and_save_job
from app.services.job_sources.greenhouse import fetch_greenhouse_jobs
from app.services.job_sources.himalayas import search_himalayas_jobs
from app.services.job_sources.lever import fetch_lever_jobs
from app.services.job_sources.remoteok import search_remoteok_jobs


def matches_filters(
    job_data: dict,
    location: str | None = None,
    employment_type: str | None = None,
) -> bool:
    if location:
        job_location = (job_data.get("location") or "").lower()
        requested_location = location.strip().lower()

        if requested_location not in job_location:
            return False

    if employment_type:
        job_type = (job_data.get("employment_type") or "").lower()

        job_type = job_type.replace("-", " ").replace("_", " ")
        requested_type = (
            employment_type.strip()
            .lower()
            .replace("-", " ")
            .replace("_", " ")
        )

        if requested_type not in job_type:
            return False

    return True


def discover_jobs(
    db: Session,
    query: str,
    country: str = "IN",
    location: str | None = None,
    employment_type: str | None = None,
    greenhouse_boards: list[str] | None = None,
    lever_sites: list[str] | None = None,
) -> dict:
    sources = [
        (
            "Himalayas",
            lambda: search_himalayas_jobs(
                query=query,
                country=country,
            ),
        ),
        (
            "Remote OK",
            lambda: search_remoteok_jobs(query=query),
        ),
    ]

    # company career boards: the request can name them, else the settings do
    if greenhouse_boards is None:
        greenhouse_boards = settings.greenhouse_board_list

    if lever_sites is None:
        lever_sites = settings.lever_site_list

    for board in greenhouse_boards:
        sources.append((
            f"Greenhouse: {board}",
            lambda board=board: fetch_greenhouse_jobs(board, query=query),
        ))

    for site in lever_sites:
        sources.append((
            f"Lever: {site}",
            lambda site=site: fetch_lever_jobs(site, query=query),
        ))

    fetched_jobs = []
    source_results = {}
    source_errors = {}

    for source_name, search_function in sources:
        try:
            source_jobs = search_function()
            fetched_jobs.extend(source_jobs)
            source_results[source_name] = len(source_jobs)

        except Exception as exc:
            source_errors[source_name] = str(exc)
            source_results[source_name] = 0

    filtered_jobs = [
        job_data
        for job_data in fetched_jobs
        if matches_filters(
            job_data,
            location=location,
            employment_type=employment_type,
        )
    ]

    saved_count = 0
    analyzed_count = 0
    analysis_errors = {}

    try:
        for job_data in filtered_jobs:
            existing_job = (
                db.query(Job)
                .filter(Job.job_url == job_data["job_url"])
                .first()
            )

            if existing_job:
                continue

            job = Job(**job_data)
            db.add(job)
            db.flush()

            saved_count += 1

            if job.description and job.description.strip():
                try:
                    analyze_and_save_job(db, job)
                    analyzed_count += 1

                except Exception as exc:
                    db.rollback()
                    analysis_errors[job.job_url] = str(exc)

                    # Save the original job even if Gemini fails.
                    job = Job(**job_data)
                    db.add(job)
                    db.flush()

            # save each job now, a later failure must not undo earlier ones
            db.commit()

    except Exception:
        db.rollback()
        raise

    return {
        "fetched_count": len(fetched_jobs),
        "filtered_count": len(filtered_jobs),
        "saved_count": saved_count,
        "analyzed_count": analyzed_count,
        "sources": source_results,
        "source_errors": source_errors,
        "analysis_errors": analysis_errors,
    }
