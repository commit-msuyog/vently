# manual check (real database / Gemini / browser), not a pytest test.
# run from backend/:  python -m scripts.manual.check_cover_letter_generator

from app.db.session import SessionLocal
from app.services.browser.candidate_data_mapper import get_candidate_data
from app.services.cover_letter_generator import generate_cover_letter


db = SessionLocal()

try:
    candidate = get_candidate_data(db, user_id=4)

    # Pass only the information needed for generation.
    candidate_info = {
        "full_name": candidate.get("full_name"),
        "summary": candidate.get("summary"),
        "skills": candidate.get("skills", []),
        "experience": candidate.get("experience", []),
        "education": candidate.get("education", []),
    }

    cover_letter = generate_cover_letter(
        candidate_data=candidate_info,
        job_title="Python Developer Intern",
        job_description="""
        We are looking for a Python Developer Intern.

        Requirements:
        - Python programming
        - Understanding of REST APIs
        - SQL and database fundamentals
        - Problem-solving skills
        - Knowledge of Git and GitHub
        """
    )

    print("\n--- GENERATED COVER LETTER ---\n")
    print(cover_letter)

finally:
    db.close()
