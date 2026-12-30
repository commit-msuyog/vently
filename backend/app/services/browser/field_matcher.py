
import re


FIELD_MAPPINGS = {
    "full_name": ["full_name", "name", "candidate_name"],
    "first_name": ["first_name"],
    "last_name": ["last_name"],
    "email": ["email"],
    "phone": ["phone"],
    "location": ["location", "city", "address"],
    "linkedin": ["linkedin"],
    "github": ["github"],
    "portfolio": ["portfolio", "website"],
    "graduation_year": ["graduation year", "passing year"],
    "cover_letter": ["cover_letter"],
    "resume_upload": ["resume"],
}


def normalize_text(value: str | None) -> str:
    if not value:
        return ""

    value = re.sub(r"([a-z])([A-Z])", r"\1 \2", value)
    value = re.sub(r"[^a-zA-Z0-9]+", " ", value)

    return " ".join(value.lower().split())


def is_graduation_year(searchable_text: str) -> bool:
    return (
        ("graduat" in searchable_text and "year" in searchable_text)
        or "passing year" in searchable_text
        or "year of passing" in searchable_text
    )


def identify_field(field: dict) -> str:
    """Identify the intended candidate data for a detected field."""

    field_type = (field.get("type") or "").lower()
    category = (field.get("field_category") or "").lower()

    searchable_text = normalize_text(" ".join([
        field.get("name") or "",
        field.get("id") or "",
        field.get("placeholder") or "",
        field.get("label") or "",
    ]))

    # "LinkedIn" is split into "linked in" by normalize_text, so names
    # like this are also checked with the spaces removed
    compact_text = searchable_text.replace(" ", "")

    if field_type == "password" or category == "file_upload":
        return "manual_review"
    if field_type == "checkbox" or category == "checkbox":
        return "checkbox_review"

    if field_type == "radio" or category == "radio":
        return "radio_review"

    if category in {"hidden", "submit"}:
        return "manual_review"

    if category == "resume_upload":
        return "resume_upload"

    if any(term in searchable_text.split() for term in ("reference", "referral", "emergency", "recruiter")):
        return "manual_review"
    if normalize_text(field.get("label")) in {"name", "legal name", "applicant name"}:
        return "full_name"
    if "given name" in searchable_text:
        return "first_name"
    if "family name" in searchable_text or "surname" in searchable_text:
        return "last_name"
    if "full name" in searchable_text or searchable_text.strip() == "name":
        return "full_name"
    if "cover letter" in searchable_text:
        return "cover_letter"
    if field_type == "email" or category == "email":
        return "email"

    if field_type == "tel" or category == "phone":
        return "phone"

    if category == "cover_letter":
        return "cover_letter"

    if category == "linkedin" or "linkedin" in compact_text:
        return "linkedin"

    if category == "github" or "github" in compact_text:
        return "github"

    if (
        category == "portfolio"
        or "portfolio" in searchable_text
        or "website" in searchable_text
    ):
        return "portfolio"

    # a date field needs a full date, not just a year
    if field_type not in {"date", "month"} and is_graduation_year(searchable_text):
        return "graduation_year"

    if category == "full_name":
        return "full_name"

    if category == "first_name" or "first name" in searchable_text:
        return "first_name"

    if category == "last_name" or "last name" in searchable_text:
        return "last_name"

    if category == "dropdown":
        if "experience" in searchable_text or "years" in searchable_text:
            return "experience"
        return "manual_review"

    if category == "long_text":
        return "manual_review"

    if any(term in searchable_text.split() for term in ["city", "location", "address"]):
        return "location"

    return "manual_review"


def match_experience_option(experience, options):
    if experience is None:
        return None

    experience = float(experience)

    for option in options:
        text = f"{option.get('text', '')} {option.get('value', '')}".lower()

        if option.get("disabled") or not option.get("value"):
            continue

        if "fresher" in text and experience == 0:
            return option["value"]

        if "5+" in text and experience >= 5:
            return option["value"]

        match = re.search(r"(\d+)\s*[-–]\s*(\d+)", text)

        if match:
            minimum, maximum = map(int, match.groups())

            if minimum <= experience < maximum:
                return option["value"]

    return None


def match_candidate_data(
    field: dict,
    candidate_data: dict,
) -> dict:
    """Match a detected field to available candidate information."""

    field_key = identify_field(field)

    candidate_value = None

    if field_key == "resume_upload":
        resume = candidate_data.get("resume")
        candidate_value = resume.get("storage_path") if resume else None

    elif field_key == "full_name":
        candidate_value = candidate_data.get("full_name")

    elif field_key == "first_name":
        full_name = candidate_data.get("full_name") or ""
        candidate_value = full_name.split()[0] if full_name.split() else None

    elif field_key == "last_name":
        full_name = candidate_data.get("full_name") or ""
        parts = full_name.split()
        candidate_value = " ".join(parts[1:]) if len(parts) > 1 else None

    elif field_key == "email":
        candidate_value = candidate_data.get("email")

    elif field_key == "phone":
        candidate_value = candidate_data.get("phone")

    elif field_key == "location":
        candidate_value = candidate_data.get("location")

    elif field_key == "linkedin":
        candidate_value = candidate_data.get("linkedin_url")

    elif field_key == "github":
        candidate_value = candidate_data.get("github_url")

    elif field_key == "portfolio":
        candidate_value = candidate_data.get("portfolio_url")

    elif field_key == "graduation_year":
        year = candidate_data.get("graduation_year")
        candidate_value = str(year) if year else None

    elif field_key == "cover_letter":
        candidate_value = None
    elif field_key == "experience":
        candidate_value = match_experience_option(
            candidate_data.get("total_experience"),
            field.get("options", [])
        )
    elif field_key == "checkbox_review":
        candidate_value = None

    elif field_key == "radio_review":
        candidate_value = None
    

    return {
        "field": field,
        "candidate_key": field_key,
        "value": candidate_value,
        "matched": candidate_value is not None,
        "requires_review": (
            field_key in {"manual_review", "checkbox_review", "radio_review"}
            or candidate_value is None
        )
    }
