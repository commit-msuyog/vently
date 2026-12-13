
from app.db.session import SessionLocal
from app.services.browser.candidate_data_mapper import get_candidate_data


db = SessionLocal()

try:
    # Replace with your own registered user ID.
    user_id = 1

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

finally:
    db.close()
