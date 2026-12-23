# manual check (real database / Gemini / browser), not a pytest test.
# run from backend/:  python -m scripts.manual.check_resume_analyzer
from app.services.resume_analyzer import analyze_resume_text


sample_resume = """
John Doe
Location: New Delhi
Phone: 9876543210

Professional Summary:
Python Developer with experience in backend development.

Skills:
Python, FastAPI, SQL, PostgreSQL, Git.

Experience:
Python Developer at ABC Technologies (2024-2025).

Education:
B.Tech in Computer Science, XYZ University.
"""

result = analyze_resume_text(sample_resume)

print(result)