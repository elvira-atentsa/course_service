import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.v1.dependencies import get_teacher_client
from app.database.base import Base
from app.database.session import get_db
from app.integrations.interfaces import ITeacherDirectoryClient
from app.main import app
from tests.conftest import auth_header

BODY = {
    "code": "INF4057",
    "title": "Architecture des Microservices",
    "description": "Microservices avec FastAPI",
    "level": "M1",
    "credits": 6,
    "hours": 45,
    "capacity": 80,
}

COURSE_FIELDS = {
    "id", "code", "title", "description", "level", "credits",
    "hours", "capacity", "status", "teacher_id", "created_at", "updated_at",
}
SUMMARY_FIELDS = {"id", "code", "status", "credits", "capacity", "teacher_id"}
ERROR_FIELDS = {"error_code", "message", "details"}


class KnownTeacher(ITeacherDirectoryClient):
    def verify_teacher_exists(self, teacher_id):
        return True


@pytest.fixture()
def client():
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
    app.dependency_overrides[get_teacher_client] = lambda: KnownTeacher()
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    engine.dispose()


ADMIN = auth_header("ADMIN")


# --- Forme des réponses ---

def test_course_response_has_exactly_the_documented_fields(client):
    r = client.post("/api/v1/courses", json=BODY, headers=ADMIN)
    assert r.status_code == 201
    assert set(r.json()) == COURSE_FIELDS


def test_list_response_shape(client):
    client.post("/api/v1/courses", json=BODY, headers=ADMIN)
    r = client.get("/api/v1/courses", headers=ADMIN)
    assert set(r.json()) == {"items", "total", "skip", "limit"}
    assert set(r.json()["items"][0]) == COURSE_FIELDS


def test_summary_response_shape(client):
    cid = client.post("/api/v1/courses", json=BODY, headers=ADMIN).json()["id"]
    r = client.get(f"/api/v1/courses/{cid}/summary", headers=auth_header("SERVICE"))
    assert set(r.json()) == SUMMARY_FIELDS


def test_performance_response_shape(client):
    cid = client.post("/api/v1/courses", json=BODY, headers=ADMIN).json()["id"]
    r = client.get(f"/api/v1/courses/{cid}/performance", headers=ADMIN)
    assert set(r.json()) == {"course_id", "items"}


# --- Valeurs par défaut documentées ---

def test_new_course_defaults(client):
    body = client.post("/api/v1/courses", json=BODY, headers=ADMIN).json()
    assert body["status"] == "ACTIVE"
    assert body["teacher_id"] is None
    assert body["code"] == "INF4057"


# --- Format d'erreur uniforme ---

@pytest.mark.parametrize(
    "method, path, kwargs, status, code",
    [
        ("get", "/api/v1/courses", {}, 401, "UNAUTHORIZED"),
        ("post", "/api/v1/courses", {"json": BODY, "headers": auth_header("STUDENT")}, 403, "FORBIDDEN"),
        ("get", "/api/v1/courses/00000000-0000-0000-0000-000000000000", {"headers": ADMIN}, 404, "COURSE_NOT_FOUND"),
        ("get", "/api/v1/courses/pas-un-uuid", {"headers": ADMIN}, 422, "VALIDATION_ERROR"),
        ("post", "/api/v1/courses", {"json": {**BODY, "credits": 0}, "headers": ADMIN}, 422, "VALIDATION_ERROR"),
    ],
)
def test_errors_follow_the_uniform_format(client, method, path, kwargs, status, code):
    r = getattr(client, method)(path, **kwargs)
    assert r.status_code == status
    body = r.json()
    assert set(body) == ERROR_FIELDS
    assert body["error_code"] == code


def test_duplicate_code_error_contract(client):
    client.post("/api/v1/courses", json=BODY, headers=ADMIN)
    r = client.post("/api/v1/courses", json=BODY, headers=ADMIN)
    assert r.status_code == 409
    assert set(r.json()) == ERROR_FIELDS
    assert r.json()["error_code"] == "COURSE_CODE_ALREADY_EXISTS"


def test_invalid_teacher_error_contract(client):
    class Unknown(ITeacherDirectoryClient):
        def verify_teacher_exists(self, teacher_id):
            return False

    app.dependency_overrides[get_teacher_client] = lambda: Unknown()
    cid = client.post("/api/v1/courses", json=BODY, headers=ADMIN).json()["id"]
    r = client.put(f"/api/v1/courses/{cid}/teacher", json={"teacher_id": "x"}, headers=ADMIN)
    assert r.status_code == 400
    assert r.json()["error_code"] == "INVALID_TEACHER"


# --- Contrat OpenAPI ---

def test_openapi_exposes_all_documented_endpoints(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert set(paths["/api/v1/courses"]) == {"get", "post"}
    assert set(paths["/api/v1/courses/{course_id}"]) == {"get", "patch"}
    assert set(paths["/api/v1/courses/{course_id}/teacher"]) == {"put"}
    assert set(paths["/api/v1/courses/{course_id}/performance"]) == {"get"}
    assert set(paths["/api/v1/courses/{course_id}/summary"]) == {"get"}
    assert "/health" in paths