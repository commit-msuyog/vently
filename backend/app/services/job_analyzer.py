
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types
from sqlalchemy.orm import Session

from app.models.job import Job
from app.models.job_analysis import JobAnalysis


load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def analyze_job_description(job_title: str, description: str) -> dict:
    if not description or not description.strip():
        raise ValueError("Job description is empty")

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise ValueError("GEMINI_API_KEY is not configured")

    client = genai.Client(api_key=api_key)
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    prompt = f"""
    Analyze the following job description.

    Job title: {job_title}

    Job description:
    {description}

    Extract only information supported by the description.

    Distinguish mandatory skills from preferred skills.
    Do not invent missing requirements.
    Return valid JSON matching the requested schema.
    """

    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema={
                "type": "OBJECT",
                "properties": {
                    "job_title": {"type": "STRING"},
                    "required_skills": {
                        "type": "ARRAY",
                        "items": {"type": "STRING"},
                    },
                    "preferred_skills": {
                        "type": "ARRAY",
                        "items": {"type": "STRING"},
                    },
                    "minimum_experience_years": {
                        "type": "INTEGER",
                        "nullable": True,
                    },
                    "employment_type": {
                        "type": "STRING",
                        "nullable": True,
                    },
                    "work_arrangement": {
                        "type": "STRING",
                        "nullable": True,
                    },
                },
                "required": [
                    "job_title",
                    "required_skills",
                    "preferred_skills",
                    "minimum_experience_years",
                    "employment_type",
                    "work_arrangement",
                ],
            },
            temperature=0.1,
        ),
    )

    if not response.text:
        raise ValueError("Gemini returned an empty response")

    return json.loads(response.text)


def analyze_and_save_job(
    db: Session,
    job: Job,
) -> JobAnalysis:
    if not job.description:
        raise ValueError("Job description is empty")

    analysis_data = analyze_job_description(
        job_title=job.title,
        description=job.description,
    )

    analysis = (
        db.query(JobAnalysis)
        .filter(JobAnalysis.job_id == job.id)
        .first()
    )

    if analysis is None:
        analysis = JobAnalysis(job_id=job.id)
        db.add(analysis)

    analysis.job_title = analysis_data["job_title"]
    analysis.required_skills = analysis_data["required_skills"]
    analysis.preferred_skills = analysis_data["preferred_skills"]
    analysis.minimum_experience_years = (
        analysis_data["minimum_experience_years"]
    )
    analysis.employment_type = analysis_data["employment_type"]
    analysis.work_arrangement = analysis_data["work_arrangement"]

    db.flush()
    return analysis

