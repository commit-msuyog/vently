
from app.services.job_analyzer import analyze_job_description

job_title = "Python Backend Developer"

description = """
We are looking for a Python Backend Developer.

Requirements:
- 2+ years of experience.
- Strong Python programming.
- Experience with FastAPI or Django.
- Knowledge of PostgreSQL and REST APIs.

Preferred:
- Docker
- AWS
- CI/CD
"""

result = analyze_job_description(job_title, description)

print(result)
