
from app.services.browser.field_matcher import match_candidate_data


candidate = {
    "full_name": "Suyog Verma",
    "email": "suyog@example.com",
    "phone": "9876543210",
    "location": "Lucknow",
    "resume": {
        "storage_path": "uploads/resume.pdf"
    },
}

fields = [
    {
        "tag": "input",
        "type": "email",
        "name": "candidate_email",
        "field_category": "email",
    },
    {
        "tag": "input",
        "type": "text",
        "name": "first_name",
    },
    {
        "tag": "input",
        "type": "text",
        "name": "last_name",
    },
    {
        "tag": "input",
        "type": "tel",
        "name": "phone",
        "field_category": "phone",
    },
]

for field in fields:
    result = match_candidate_data(field, candidate)
    print(result)
