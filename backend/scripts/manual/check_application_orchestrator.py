# manual check (real database / Gemini / browser), not a pytest test.
# run from backend/:  python -m scripts.manual.check_application_orchestrator

from pathlib import Path

from app.db.session import SessionLocal
from app.models.job import Job
from app.services.application_orchestrator import ApplicationOrchestrator


db = SessionLocal()
orchestrator = ApplicationOrchestrator(db)

try:
    # 1. Display available jobs.
    print("\nAVAILABLE JOBS")

    jobs = db.query(Job).all()

    for job in jobs:
        print(f"ID: {job.id} | {job.title} | {job.company}")

    # 2. Prepare application.
    html_path = Path("tests/fixtures/test_application.html").resolve()
    url = html_path.as_uri()

    result = orchestrator.prepare_application(
        url=url,
        user_id=4,
        job_id=4,
    )

    # 3. Display application report.
    print("\n========== APPLICATION REPORT ==========")

    print("Status:", result["status"])
    print("Job:", result.get("job"))
    print("Page:", result["page"])
    print("Forms detected:", result["forms_detected"])

    # 4. Display form filling details.
    print("\n========== FORM FILLING ==========")

    fill_result = result.get("fill_result") or {}

    for key in ["total_fields", "filled", "uploaded", "selected", "skipped", "failed"]:
        print(f"{key}: {fill_result.get(key)}")

    print("\n========== FIELD DETAILS ==========")

    for item in fill_result.get("results", []):
        print(item)

    # 5. Display generated cover letter.
    print("\n========== COVER LETTER ==========")

    letter = result.get("cover_letter")

    if letter:
        print("Status:", letter["status"])
        print(letter["content"])

    # 6. Display manual review fields.
    print("\n========== MANUAL REVIEW ==========")

    for item in result.get("review_fields", []):
        print(item["candidate_key"], "-", item["reason"])

    print("\nSUBMISSION STATUS:", result["submission_status"])

    input("\nPress Enter to close the browser...")

finally:
    orchestrator.close()
    db.close()
