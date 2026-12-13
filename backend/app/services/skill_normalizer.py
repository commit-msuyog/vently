
import re
import unicodedata


SKILL_ALIASES = {
    # Programming languages
    "js": "javascript",
    "javascript": "javascript",
    "ts": "typescript",
    "typescript": "typescript",
    "golang": "go",
    "go lang": "go",
    "go": "go",

    # JavaScript ecosystem
    "node": "node.js",
    "nodejs": "node.js",
    "node.js": "node.js",
    "react.js": "react",
    "reactjs": "react",
    "react native": "react native",
    "nextjs": "next.js",
    "next js": "next.js",

    # Python ecosystem
    "py": "python",
    "sklearn": "scikit-learn",
    "scikit learn": "scikit-learn",
    "scikit-learn": "scikit-learn",
    "pytorch": "pytorch",
    "torch": "pytorch",
    "cv2": "opencv",
    "opencv-python": "opencv",

    # Databases
    "postgres": "postgresql",
    "postgresql": "postgresql",
    "mongo": "mongodb",
    "mongo db": "mongodb",
    "mysql": "mysql",

    # Cloud and DevOps
    "k8s": "kubernetes",
    "amazon web services": "aws",
    "google cloud platform": "gcp",
    "continuous integration": "ci/cd",
    "continuous delivery": "ci/cd",
    "continuous deployment": "ci/cd",
    "ci cd": "ci/cd",

    # AI / ML
    "llm": "llms",
    "large language model": "llms",
    "large language models": "llms",
    "yolo": "yolov8",
    "yolo v8": "yolov8",
    "tensorflow": "tensorflow",
    "tf": "tensorflow",

    # APIs
    "rest api": "rest apis",
    "restful api": "rest apis",
    "restful apis": "rest apis",
}


def normalize_skill(skill: str) -> str:
    if not isinstance(skill, str):
        return ""

    normalized = unicodedata.normalize("NFKC", skill)
    normalized = normalized.strip().lower()
    normalized = re.sub(r"\s+", " ", normalized)

    # First try exact alias matching.
    if normalized in SKILL_ALIASES:
        return SKILL_ALIASES[normalized]

    # Normalize selected punctuation variants.
    compact = re.sub(r"[\s._-]+", "", normalized)

    for alias, canonical in SKILL_ALIASES.items():
        alias_compact = re.sub(r"[\s._-]+", "", alias)

        if compact == alias_compact:
            return canonical

    return normalized


def normalize_skills(skills: list[str]) -> set[str]:
    return {
        normalized
        for skill in skills
        if (normalized := normalize_skill(skill))
    }


def find_matched_skills(
    candidate_skills: list[str],
    job_skills: list[str],
) -> list[str]:
    candidate_normalized = normalize_skills(candidate_skills)
    job_normalized = normalize_skills(job_skills)

    return sorted(candidate_normalized & job_normalized)
