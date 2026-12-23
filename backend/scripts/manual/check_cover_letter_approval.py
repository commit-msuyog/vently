# manual check (real database / Gemini / browser), not a pytest test.
# run from backend/:  python -m scripts.manual.check_cover_letter_approval

from pathlib import Path

from app.db.session import SessionLocal
from app.models.job import Job
from app.services.application_orchestrator import ApplicationOrchestrator
from app.services.browser.candidate_data_mapper import get_candidate_data
from app.services.cover_letter_generator import generate_cover_letter
from app.services.browser.page_inspector import inspect_page
from app.services.browser.field_matcher import match_candidate_data
from app.services.browser.form_filler import fill_application_form


db = SessionLocal()
orchestrator = ApplicationOrchestrator(db)

try:
    job = db.query(Job).filter(Job.id == 4).first()

    if not job or not job.description:
        raise ValueError("Test job or description not found.")

    candidate = get_candidate_data(db, user_id=4)

    candidate_info = {
        "full_name": candidate.get("full_name"),
        "summary": candidate.get("summary"),
        "skills": candidate.get("skills", []),
        "experience": candidate.get("experience", []),
        "education": candidate.get("education", []),
    }

    # 1. Generate cover letter.
    cover_letter = generate_cover_letter(
        candidate_data=candidate_info,
        job_title=job.title,
        job_description=job.description,
    )

    print("\nGENERATED COVER LETTER")
    print("=" * 45)
    print(cover_letter)

    # 2. Simulate candidate approval.
    approved = input(
        "\nApprove this cover letter for the test? (yes/no): "
    ).strip().lower()

    if approved != "yes":
        print("Approval declined. Nothing will be filled.")
        raise SystemExit

    # 3. Open test application page.
    orchestrator.browser_manager.start()
    orchestrator.page = orchestrator.browser_manager.open_page(
        Path("tests/fixtures/test_application.html").resolve().as_uri()
    )

    page_info = inspect_page(orchestrator.page)

    mappings = []

    for form in page_info["forms"]:
        for field in form["fields"]:
            mappings.append(
                match_candidate_data(field, candidate)
            )

    # 4. Fill using approved cover letter.
    result = fill_application_form(
        orchestrator.page,
        mappings,
        approved_cover_letter=cover_letter,
    )

    print("\nAPPROVAL TEST RESULT")
    print("=" * 45)
    print(result)

    # Verify what is actually in the browser.
    cover_letter_value = orchestrator.page.locator(
        "#cover_letter"
    ).input_value()

    print("\nCOVER LETTER FILLED:", bool(cover_letter_value))
    print("MATCHES APPROVED TEXT:", cover_letter_value == cover_letter)

    input("\nPress Enter to close the browser...")

finally:
    orchestrator.close()
    db.close()
