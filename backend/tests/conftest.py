import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db.dependencies import get_db
from app.db.session import Base
from app.main import app


# tests run on a separate database on the same server
TEST_DATABASE_URL = make_url(settings.database_url).set(database="vently_test")

test_engine = create_engine(TEST_DATABASE_URL)
TestSession = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)


@pytest.fixture
def db_session():
    Base.metadata.create_all(bind=test_engine)
    session = TestSession()

    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def client(db_session):
    def override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def register_and_login(client, email="user@example.com"):
    client.post(
        "/api/v1/users/register",
        json={
            "full_name": "Test User",
            "email": email,
            "password": "TestPassword123!",
        },
    )

    response = client.post(
        "/api/v1/users/login",
        json={"email": email, "password": "TestPassword123!"},
    )

    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def auth_headers(client):
    return register_and_login(client)


@pytest.fixture
def make_site():
    """Start local web servers; they are stopped after the test."""

    from tests.support.site import Site

    sites = []

    def start():
        site = Site().start()
        sites.append(site)
        return site

    yield start

    for site in sites:
        site.stop()
