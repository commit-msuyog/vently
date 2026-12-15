
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.services.application_orchestrator import ApplicationOrchestrator


# Use your existing database configuration.
from app.db.session import SessionLocal

from pathlib import Path


db = SessionLocal()
orchestrator = ApplicationOrchestrator(db)

try:
    html_path = Path("test_application.html").resolve()
    url = html_path.as_uri()

    result = orchestrator.prepare_application(
        url=url,
        user_id=4,
    )

    print("\nAPPLICATION ORCHESTRATOR RESULT")
    print("=" * 45)

    print("Status:", result["status"])
    print("Page:", result["page"])
    print("Forms detected:", result["forms_detected"])

    if result["fill_result"]:
        print("\nFILL RESULT:")
        print(result["fill_result"])

    print("\nREVIEW REQUIRED:", result.get("review_required"))

    print("\nSUBMISSION STATUS:", result.get("submission_status"))

    input("\nPress Enter to close the browser...")

finally:
    orchestrator.close()
    db.close()
