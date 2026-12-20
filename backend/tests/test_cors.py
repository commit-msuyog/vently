from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import app


client = TestClient(app)


def preflight(origin: str):
    return client.options(
        "/api/v1/jobs/",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )


def test_allowed_origin_gets_cors_headers():
    response = preflight("http://localhost:3000")

    assert response.status_code == 200
    assert (
        response.headers["access-control-allow-origin"]
        == "http://localhost:3000"
    )


def test_unknown_origin_is_rejected():
    response = preflight("https://evil.example")

    assert "access-control-allow-origin" not in response.headers


def test_cors_origins_are_split_and_trimmed():
    settings = Settings(
        database_url="postgresql+psycopg://u:p@localhost/db",
        secret_key="x",
        cors_origins=" http://a.com , ,http://b.com ",
    )

    assert settings.cors_origin_list == ["http://a.com", "http://b.com"]
