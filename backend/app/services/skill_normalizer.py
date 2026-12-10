
import re


SKILL_ALIASES = {
    "sklearn": "scikit-learn",
    "scikit learn": "scikit-learn",
    "opencv-python": "opencv",
    "cv2": "opencv",
    "js": "javascript",
    "ts": "typescript",
    "rest api": "rest apis",
    "restful api": "rest apis",
    "restful apis": "rest apis",
    "llm": "llms",
    "large language models": "llms",
    "yolo": "yolov8",
}


def normalize_skill(skill: str) -> str:
    normalized = re.sub(r"\s+", " ", skill.strip().lower())
    return SKILL_ALIASES.get(normalized, normalized)


def normalize_skills(skills: list[str]) -> set[str]:
    return {
        normalize_skill(skill)
        for skill in skills
        if isinstance(skill, str) and skill.strip()
    }


def find_matched_skills(
    candidate_skills: list[str],
    job_skills: list[str],
) -> list[str]:
    candidate_normalized = normalize_skills(candidate_skills)
    job_normalized = normalize_skills(job_skills)

    return sorted(candidate_normalized & job_normalized)
