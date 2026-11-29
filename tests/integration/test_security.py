import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.base import Base
from app.database.session import get_db
from app.main import app
from tests.conftest import auth_header

BODY = {"code": "INF101", "title": "Intro", "credits": 3, "hours": 30}


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:  # sans jeton par défaut
        yield c
    app.dependency_overrides.clear()
    engine.dispose()


def test_no_token_returns_401(client):
    r = client.get("/api/v1/courses")
    assert r.status_code == 401
    assert r.json()["error_code"] == "UNAUTHORIZED"


def test_invalid_token_returns_401(client):
    r = client.get("/api/v1/courses", headers={"Authorization": "Bearer nimportequoi"})
    assert r.status_code == 401


def test_expired_token_returns_401(client):
    r = client.get("/api/v1/courses", headers=auth_header("ADMIN", expires_in=-10))
    assert r.status_code == 401


def test_unknown_role_returns_401(client):
    r = client.get("/api/v1/courses", headers=auth_header("HACKER"))
    assert r.status_code == 401


@pytest.mark.parametrize("role", ["TEACHER", "STUDENT", "SERVICE"])
def test_non_admin_cannot_create(client, role):
    r = client.post("/api/v1/courses", json=BODY, headers=auth_header(role))
    assert r.status_code == 403
    assert r.json()["error_code"] == "FORBIDDEN"


def test_admin_can_create_and_everyone_can_read(client):
    created = client.post("/api/v1/courses", json=BODY, headers=auth_header("ADMIN"))
    assert created.status_code == 201
    course_id = created.json()["id"]

    for role in ["ADMIN", "TEACHER", "STUDENT", "SERVICE"]:
        h = auth_header(role)
        assert client.get("/api/v1/courses", headers=h).status_code == 200
        assert client.get(f"/api/v1/courses/{course_id}", headers=h).status_code == 200


def test_non_admin_cannot_patch(client):
    created = client.post("/api/v1/courses", json=BODY, headers=auth_header("ADMIN")).json()
    r = client.patch(
        f"/api/v1/courses/{created['id']}",
        json={"title": "X"},
        headers=auth_header("STUDENT"),
    )
    assert r.status_code == 403


def test_health_is_public(client):
    assert client.get("/health").status_code in (200, 503)