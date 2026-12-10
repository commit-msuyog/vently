
from app.db.session import SessionLocal
from app.models.job import Job
from app.models.job_analysis import JobAnalysis
from app.services.job_analyzer import analyze_and_save_job


def main():
    db = SessionLocal()

    successful = 0
    failed = 0
    skipped = 0

    try:
        jobs = (
            db.query(Job)
            .outerjoin(
                JobAnalysis,
                Job.id == JobAnalysis.job_id,
            )
            .filter(JobAnalysis.id.is_(None))
            .filter(Job.description.isnot(None))
            .all()
        )

        print(f"Found {len(jobs)} jobs to analyze.\n")

        for job in jobs:
            if not job.description.strip():
                skipped += 1
                print(f"[SKIPPED] {job.id}: Empty description")
                continue

            try:
                analyze_and_save_job(db, job)

                # Commit each successful analysis independently.
                db.commit()

                successful += 1
                print(f"[SUCCESS] {job.id}: {job.title}")

            except Exception as exc:
                db.rollback()
                failed += 1

                print(f"[FAILED] {job.id}: {job.title}")
                print(f"         Error: {exc}")

        print("\nAnalysis completed.")
        print(f"Successful: {successful}")
        print(f"Failed: {failed}")
        print(f"Skipped: {skipped}")

    finally:
        db.close()


if __name__ == "__main__":
    main()
