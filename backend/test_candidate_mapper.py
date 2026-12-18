
from app.db.session import SessionLocal
from app.services.browser.candidate_data_mapper import get_candidate_data


db = SessionLocal()

from app.models.user import User
from app.models.candidate_profile import CandidateProfile

print("\nALL USERS:")
for user in db.query(User).all():
    print(user.id, user.email)

print("\nALL CANDIDATE PROFILES:")
for profile in db.query(CandidateProfile).all():
    print(
        "Profile ID:", profile.id,
        "User ID:", profile.user_id,
        "Phone:", profile.phone
    )

try:
    # Replace with your own registered user ID.
    user_id = 4

    candidate = get_candidate_data(
        db=db,
        user_id=user_id,
    )

    print("\nCANDIDATE DATA")
    print("=" * 40)

    print("Name:", candidate["full_name"])
    print("Email:", candidate["email"])
    print("Phone:", candidate["phone"])
    print("Location:", candidate["location"])
    print("Resume:", candidate["resume"]["filename"] if candidate["resume"] else None)
    print("Total Professional Experience:", candidate["total_experience"], "years")
    print("\nEXPERIENCE RECORDS:")
    for item in candidate["experience"]:
        print({
            "type": item.get("experience_type"),
            "start_date": item.get("start_date"),
            "end_date": item.get("end_date"),
        })

finally:
    db.close()
