import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.base import Base
from app.database.session import get_db
from app.main import app
from tests.conftest import auth_header

BODY = {
    "code": "INF101",
    "title": "Intro",
    "level": "L1",
    "credits": 3,
    "hours": 30,
    "capacity": 50,
}
ZERO_UUID = "00000000-0000-0000-0000-000000000000"


@pytest.fixture()
def env():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False)

    def override_get_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        course = c.post(
            "/api/v1/courses", json=BODY, headers=auth_header("ADMIN")
        ).json()
        yield c, course["id"]
    app.dependency_overrides.clear()
    engine.dispose()


def url(course_id):
    return f"/api/v1/courses/{course_id}/summary"


def test_service_gets_light_summary(env):
    c, cid = env
    r = c.get(url(cid), headers=auth_header("SERVICE"))
    assert r.status_code == 200
    body = r.json()
    assert body == {
        "id": cid,
        "code": "INF101",
        "status": "ACTIVE",
        "credits": 3,
        "capacity": 50,
        "teacher_id": None,
    }


def test_inactive_course_is_returned_with_its_status(env):
    c, cid = env
    c.patch(
        f"/api/v1/courses/{cid}",
        json={"status": "INACTIVE"},
        headers=auth_header("ADMIN"),
    )
    r = c.get(url(cid), headers=auth_header("SERVICE"))
    assert r.status_code == 200
    assert r.json()["status"] == "INACTIVE"


def test_unknown_course_returns_404(env):
    c, _ = env
    r = c.get(url(ZERO_UUID), headers=auth_header("SERVICE"))
    assert r.status_code == 404
    assert r.json()["error_code"] == "COURSE_NOT_FOUND"


@pytest.mark.parametrize("role", ["ADMIN", "TEACHER", "STUDENT"])
def test_non_service_roles_get_403(env, role):
    c, cid = env
    assert c.get(url(cid), headers=auth_header(role)).status_code == 403


def test_no_token_returns_401(env):
    c, cid = env
    assert c.get(url(cid)).status_code == 401


def test_invalid_uuid_returns_422(env):
    c, _ = env
    r = c.get(url("pas-un-uuid"), headers=auth_header("SERVICE"))
    assert r.status_code == 422