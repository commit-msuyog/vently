
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

from app.schemas.candidate_profile import CandidateProfileCreate


load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def analyze_resume_text(resume_text: str) -> dict:
    if not resume_text.strip():
        raise ValueError("Resume text is empty")

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise ValueError("GEMINI_API_KEY is not configured")

    client = genai.Client(api_key=api_key)
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    prompt = f"""
    Extract candidate information from this resume.

    Return:
    - phone
    - location
    - professional summary
    - skills
    - experience
    - education

    Rules:
    - Do not invent information.
    - Use null for missing individual fields.
    - Use empty lists for missing skills, experience, or education.
    - Keep experience and education as structured objects.

    Experience classification:
    - Full-time employment → full_time
    - Internship → internship
    - Freelance work → freelance
    - Contract employment → contract
    - Open-source contributions → open_source
    - Personal projects → personal_project
    - College or academic projects → academic_project
    - If the type cannot be determined, use personal_project only when it is clearly a project.
    - Never assume employment type from job title alone.
    - Never invent start or end dates.
    - Use YYYY-MM-DD only when the exact date is known.
    - If only a year is available, use null for the date.

    Resume:
    {resume_text}
    """

    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema={
                        "type": "OBJECT",
                        "properties": {
                            "phone": {"type": "STRING", "nullable": True},
                            "location": {"type": "STRING", "nullable": True},
                            "summary": {"type": "STRING", "nullable": True},
                            "skills": {
                                "type": "ARRAY",
                                "items": {"type": "STRING"},
                            },
                            "experience": {
                                "type": "ARRAY",
                                "items": {
                                    "type": "OBJECT",
                                    "properties": {
                                        "job_title": {"type": "STRING", "nullable": True},
                                        "company": {"type": "STRING", "nullable": True},
                                        "experience_type": {
                                            "type": "STRING",
                                            "enum": [
                                                "full_time",
                                                "internship",
                                                "freelance",
                                                "contract",
                                                "open_source",
                                                "personal_project",
                                                "academic_project",
                                            ],
                                        },
                                        "location": {"type": "STRING", "nullable": True},
                                        "start_date": {"type": "STRING", "nullable": True},
                                        "end_date": {"type": "STRING", "nullable": True},
                                        "description": {"type": "STRING", "nullable": True},
                                    },
                                    "required": [
                                        "job_title",
                                        "company",
                                        "experience_type",
                                        "location",
                                        "start_date",
                                        "end_date",
                                        "description",
                                    ],
                                },
                            },
                            "education": {
                                "type": "ARRAY",
                                "items": {
                                    "type": "OBJECT",
                                    "properties": {
                                        "degree": {"type": "STRING", "nullable": True},
                                        "institution": {"type": "STRING", "nullable": True},
                                        "field_of_study": {"type": "STRING", "nullable": True},
                                        "start_date": {"type": "STRING", "nullable": True},
                                        "end_date": {"type": "STRING", "nullable": True},
                                    },
                                    "required": [
                                        "degree", "institution", "field_of_study",
                                        "start_date", "end_date",
                                    ],
                                },
                            },
                        },
                        "required": [
                            "phone", "location", "summary",
                            "skills", "experience", "education",
                        ],
                    },
                    temperature=0.1,
                ),
            )

            if not response.text:
                raise ValueError("Gemini returned an empty response")

            profile = CandidateProfileCreate.model_validate_json(
                response.text
            )

            return profile.model_dump()

        except Exception as exc:
            if getattr(exc, "code", None) not in (429, 500, 503):
                raise

            if attempt == 2:
                raise

            time.sleep(2 ** attempt)
