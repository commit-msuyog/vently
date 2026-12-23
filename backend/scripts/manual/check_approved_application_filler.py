# manual check (real database / Gemini / browser), not a pytest test.
# run from backend/:  python -m scripts.manual.check_approved_application_filler
from app.db.session import SessionLocal
from app.services.approved_application_filler import (
    ApprovedApplicationFiller,
)

APPLICATION_ID = 1  # Replace with your actual approved application ID
USER_ID = 4


db = SessionLocal()
filler = ApprovedApplicationFiller(db)

try:
    result = filler.fill_approved_application(
        application_id=APPLICATION_ID,
        user_id=USER_ID,
    )

    print("\n========== APPROVED APPLICATION REPORT ==========")
    print("Status:", result["status"])
    print("Application ID:", result["application_id"])
    print("Page:", result["page"])

    print("\n========== FORM FILLING ==========")
    for key, value in result["fill_result"].items():
        if key != "results":
            print(f"{key}: {value}")

    print("\n========== FIELD DETAILS ==========")
    for field in result["fill_result"]["results"]:
        print(field)

    print("\nSubmission Status:", result["submission_status"])

    input("\nPress Enter to close the browser...")

finally:
    filler.close()
    db.close()