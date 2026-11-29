import pytest
from app.api.v1.dependencies import get_teacher_client
from app.core.exceptions import TeacherServiceUnavailableException
from app.integrations.interfaces import ITeacherDirectoryClient
from tests.conftest import auth_header
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.base import Base
from app.database.session import get_db
from app.main import app


@pytest.fixture()
def client():
    # StaticPool : la base en mémoire est partagée entre les threads de FastAPI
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
    with TestClient(app) as c:
        c.headers.update(auth_header("ADMIN"))
        yield c
    app.dependency_overrides.clear()


BODY = {
    "code": "inf4057",
    "title": "Architecture des Microservices",
    "level": "M1",
    "credits": 6,
    "hours": 45,
    "capacity": 80,
}


def test_create_course(client):
    r = client.post("/api/v1/courses", json=BODY)
    assert r.status_code == 201
    data = r.json()
    assert data["code"] == "INF4057"
    assert data["status"] == "ACTIVE"
    assert data["teacher_id"] is None


def test_create_duplicate_returns_409(client):
    client.post("/api/v1/courses", json=BODY)
    r = client.post("/api/v1/courses", json=BODY)
    assert r.status_code == 409
    assert r.json()["error_code"] == "COURSE_CODE_ALREADY_EXISTS"


def test_create_invalid_returns_422(client):
    r = client.post("/api/v1/courses", json={**BODY, "credits": 0})
    assert r.status_code == 422
    assert r.json()["error_code"] == "VALIDATION_ERROR"


def test_get_details_and_404(client):
    created = client.post("/api/v1/courses", json=BODY).json()
    ok = client.get(f"/api/v1/courses/{created['id']}")
    assert ok.status_code == 200
    assert ok.json()["code"] == "INF4057"

    missing = client.get("/api/v1/courses/00000000-0000-0000-0000-000000000000")
    assert missing.status_code == 404
    assert missing.json()["error_code"] == "COURSE_NOT_FOUND"


def test_get_with_invalid_uuid_returns_422(client):
    r = client.get("/api/v1/courses/pas-un-uuid")
    assert r.status_code == 422


def test_list_filters_and_pagination(client):
    for code, level in [("INF101", "L1"), ("INF301", "L3"), ("INF302", "L3")]:
        client.post("/api/v1/courses", json={**BODY, "code": code, "level": level})

    r = client.get("/api/v1/courses")
    assert r.json()["total"] == 3

    r = client.get("/api/v1/courses", params={"level": "L3"})
    assert r.json()["total"] == 2

    r = client.get("/api/v1/courses", params={"skip": 1, "limit": 1})
    body = r.json()
    assert body["total"] == 3 and len(body["items"]) == 1

    r = client.get("/api/v1/courses", params={"limit": 0})
    assert r.status_code == 422


def test_list_empty_is_200(client):
    r = client.get("/api/v1/courses", params={"level": "M2"})
    assert r.status_code == 200
    assert r.json()["items"] == []


def test_patch_partial_update(client):
    created = client.post("/api/v1/courses", json=BODY).json()
    r = client.patch(f"/api/v1/courses/{created['id']}", json={"title": "Nouveau titre"})
    assert r.status_code == 200
    assert r.json()["title"] == "Nouveau titre"
    assert r.json()["level"] == "M1"


def test_patch_unknown_returns_404(client):
    r = client.patch(
        "/api/v1/courses/00000000-0000-0000-0000-000000000000", json={"title": "X"}
    )
    assert r.status_code == 404
    
class StubTeacherClient(ITeacherDirectoryClient):
    mode = "ok"  # "ok" | "unknown" | "down"

    def verify_teacher_exists(self, teacher_id):
        if self.mode == "down":
            raise TeacherServiceUnavailableException()
        return self.mode == "ok"


@pytest.fixture()
def teacher_stub():
    stub = StubTeacherClient()
    app.dependency_overrides[get_teacher_client] = lambda: stub
    yield stub
    app.dependency_overrides.pop(get_teacher_client, None)


def test_assign_teacher_ok(client, teacher_stub):
    c = client.post("/api/v1/courses", json=BODY).json()
    r = client.put(f"/api/v1/courses/{c['id']}/teacher", json={"teacher_id": "tch-042"})
    assert r.status_code == 200
    assert r.json()["teacher_id"] == "tch-042"


def test_assign_unknown_teacher_returns_400(client, teacher_stub):
    teacher_stub.mode = "unknown"
    c = client.post("/api/v1/courses", json=BODY).json()
    r = client.put(f"/api/v1/courses/{c['id']}/teacher", json={"teacher_id": "x"})
    assert r.status_code == 400
    assert r.json()["error_code"] == "INVALID_TEACHER"


def test_assign_teacher_directory_down_returns_503(client, teacher_stub):
    teacher_stub.mode = "down"
    c = client.post("/api/v1/courses", json=BODY).json()
    r = client.put(f"/api/v1/courses/{c['id']}/teacher", json={"teacher_id": "tch-1"})
    assert r.status_code == 503
    assert r.json()["error_code"] == "TEACHER_SERVICE_UNAVAILABLE"
    # course_db n'a pas été modifiée
    after = client.get(f"/api/v1/courses/{c['id']}").json()
    assert after["teacher_id"] is None


def test_assign_teacher_unknown_course_returns_404(client, teacher_stub):
    r = client.put(
        "/api/v1/courses/00000000-0000-0000-0000-000000000000/teacher",
        json={"teacher_id": "tch-1"},
    )
    assert r.status_code == 404


def test_assign_teacher_requires_admin(client, teacher_stub):
    c = client.post("/api/v1/courses", json=BODY).json()
    r = client.put(
        f"/api/v1/courses/{c['id']}/teacher",
        json={"teacher_id": "tch-1"},
        headers=auth_header("TEACHER"),
    )
    assert r.status_code == 403