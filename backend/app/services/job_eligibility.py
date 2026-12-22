import re

# a candidate with 8 months can still apply to a "1 year" job,
# but not to a "2 years" one
EXPERIENCE_TOLERANCE_MONTHS = 6

YEAR = r"(20\d{2})"
YEAR_LIST = rf"{YEAR}(?:\s*(?:,|/|&|-|–|to|and|or)\s*{YEAR})*"
BATCH_WORDS = (
    r"(?:batch|class|pass[\s-]?outs?|graduating|graduation|"
    r"graduates?|graduated|grads?)"
)
FILLER = r"(?:\s+(?:of|in|from|year|for|batch|class))*\s*[:\-]?\s*"

# "batch of 2025", "graduating in 2025 or 2026", "class of 2026"
BATCH_BEFORE = re.compile(rf"\b{BATCH_WORDS}{FILLER}{YEAR_LIST}", re.IGNORECASE)
# "2025 batch", "2025/2026 passouts", "2026 graduates"
BATCH_AFTER = re.compile(rf"{YEAR_LIST}\s*{BATCH_WORDS}\b", re.IGNORECASE)

OR_LATER = re.compile(
    r"^\s*(?:or\s+later|and\s+later|onwards?|and\s+above|and\s+beyond|\+)",
    re.IGNORECASE,
)
OR_EARLIER = re.compile(
    r"^\s*(?:or\s+earlier|and\s+earlier|or\s+before|and\s+before)",
    re.IGNORECASE,
)

ROLE_STOP_WORDS = {"a", "an", "the", "and", "of", "for", "in", "at"}


def extract_batch_mentions(text: str | None) -> list[dict]:
    """Find graduation batches a job asks for, e.g. "2025 batch"."""

    if not text:
        return []

    mentions = []

    for pattern in (BATCH_BEFORE, BATCH_AFTER):
        for match in pattern.finditer(text):
            years = {int(y) for y in re.findall(r"20\d{2}", match.group(0))}
            tail = text[match.end(): match.end() + 25]

            if OR_LATER.match(tail):
                mode = "later"
            elif OR_EARLIER.match(tail):
                mode = "earlier"
            else:
                mode = "exact"

            mentions.append({"years": years, "mode": mode})

    return mentions


def batch_allows(mention: dict, graduation_year: int) -> bool:
    years = mention["years"]

    if mention["mode"] == "later":
        return graduation_year >= min(years)

    if mention["mode"] == "earlier":
        return graduation_year <= max(years)

    return graduation_year in years


def describe_batch(mention: dict) -> str:
    years = sorted(mention["years"])
    text = " / ".join(str(year) for year in years)

    if mention["mode"] == "later":
        return f"{years[0]} or later"

    if mention["mode"] == "earlier":
        return f"{years[-1]} or earlier"

    return text


def check_eligibility(
    *,
    graduation_year: int | None,
    total_professional_months: float,
    minimum_experience_years: int | None,
    job_text: str | None,
) -> dict:
    """Hard requirements: experience needed and graduation batch."""

    reasons = []
    warnings = []

    if minimum_experience_years and minimum_experience_years > 0:
        required_months = minimum_experience_years * 12

        if total_professional_months + EXPERIENCE_TOLERANCE_MONTHS < required_months:
            reasons.append(
                f"Needs {minimum_experience_years} year(s) of experience; "
                f"you have {total_professional_months / 12:.1f}."
            )

    mentions = extract_batch_mentions(job_text)

    if mentions:
        if graduation_year is None:
            warnings.append(
                "This job names a graduation batch. "
                "Set your graduation year to check it."
            )
        elif not any(batch_allows(m, graduation_year) for m in mentions):
            listed = " or ".join(
                dict.fromkeys(describe_batch(m) for m in mentions)
            )
            reasons.append(
                f"Listed for the {listed} batch; you graduate in {graduation_year}."
            )

    return {
        "eligible": not reasons,
        "ineligible_reasons": reasons,
        "eligibility_warnings": warnings,
    }


def normalize_employment_type(value: str | None, title: str | None = None) -> str | None:
    """Map free text like "Full Time" to internship/full_time/part_time/contract."""

    text = re.sub(r"[^a-z]", "", (value or "").lower())

    if "intern" in text:
        return "internship"

    if "parttime" in text:
        return "part_time"

    if "fulltime" in text or text in {"permanent", "fte"}:
        return "full_time"

    if any(word in text for word in ("contract", "freelance", "temporary")):
        return "contract"

    if not text and "intern" in (title or "").lower():
        return "internship"

    return None


def is_remote(job_location: str | None, work_arrangement: str | None) -> bool:
    location = (job_location or "").lower()

    return (
        "remote" in location
        or "anywhere" in location
        or "worldwide" in location
        or (work_arrangement or "").strip().lower() == "remote"
    )


def location_matches(job_location: str, preferred_locations: list[str]) -> bool:
    """"Delhi, India" matches a preference of "New Delhi" or "India"."""

    parts = [
        part.strip()
        for part in re.split(r"[,/;|()\-]", job_location.lower())
        if len(part.strip()) >= 3
    ]

    for place in preferred_locations:
        place = place.lower().strip()

        if any(part in place or place in part for part in parts):
            return True

    return False


def role_tokens(text: str) -> set[str]:
    return {
        word
        for word in re.findall(r"[a-z0-9+#]+", text.lower())
        if word not in ROLE_STOP_WORDS
    }


def title_matches_role(title: str, desired_role: str) -> bool:
    """Every word of the desired role must appear in the job title."""

    wanted = role_tokens(desired_role)

    return bool(wanted) and wanted <= role_tokens(title)


def check_preferences(
    *,
    preferred_employment_types: list[str],
    preferred_locations: list[str],
    desired_roles: list[str],
    job_title: str,
    employment_type: str | None,
    job_location: str | None,
    work_arrangement: str | None = None,
) -> dict:
    """What the candidate wants. Unknown job details never block a job."""

    reasons = []

    if preferred_employment_types:
        job_type = normalize_employment_type(employment_type, job_title)

        if job_type and job_type not in preferred_employment_types:
            reasons.append(
                f"Job type ({job_type}) is not in your preferred types."
            )

    if preferred_locations and job_location:
        if not is_remote(job_location, work_arrangement) and not location_matches(
            job_location, preferred_locations
        ):
            reasons.append(
                f"Location ({job_location}) is not in your preferred locations."
            )

    if desired_roles and not any(
        title_matches_role(job_title, role) for role in desired_roles
    ):
        reasons.append("Job title does not match your desired roles.")

    return {
        "matches_preferences": not reasons,
        "preference_reasons": reasons,
    }
