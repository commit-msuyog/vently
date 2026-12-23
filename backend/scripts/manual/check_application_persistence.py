# manual check (real database / Gemini / browser), not a pytest test.
# run from backend/:  python -m scripts.manual.check_application_persistence

from app.db.session import SessionLocal
from app.models.application import Application

db = SessionLocal()

try:
    application = (
        db.query(Application)
        .filter(
            Application.user_id == 4,
            Application.job_id == 4,
        )
        .first()
    )

    if not application:
        print("Application not found in database.")
    else:
        print("\nAPPLICATION DATABASE RECORD")
        print("=" * 40)
        print("Application ID:", application.id)
        print("User ID:", application.user_id)
        print("Job ID:", application.job_id)
        print("Application status:", application.status)
        print("Review status:", application.review_status)
        print("Generated cover letter exists:", bool(application.generated_cover_letter))
        print("Approved cover letter:", application.approved_cover_letter)
        print("Reviewed at:", application.reviewed_at)

        print("\nPREPARATION DATA")
        print(application.preparation_data)

finally:
    db.close()
