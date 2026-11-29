import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.exceptions import DuplicateCourseCodeException
from app.core.handlers import register_exception_handlers
from app.schemas.course import CourseCreate, CourseUpdate


def valid_payload(**kw):
    data = dict(code="inf4057", title="  Microservices  ", credits=6, hours=45)
    data.update(kw)
    return data


def test_code_is_normalized_and_title_stripped():
    c = CourseCreate(**valid_payload())
    assert c.code == "INF4057"
    assert c.title == "Microservices"


@pytest.mark.parametrize(
    "bad",
    [
        dict(credits=0),
        dict(hours=-5),
        dict(capacity=0),
        dict(code="INF 4057"),
        dict(code="A"),
        dict(title="   "),
    ],
)
def test_create_rejects_invalid_data(bad):
    with pytest.raises(ValidationError):
        CourseCreate(**valid_payload(**bad))


def test_update_is_partial():
    u = CourseUpdate(title="Nouveau")
    assert u.model_dump(exclude_unset=True) == {"title": "Nouveau"}


def test_error_format_for_business_exception():
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/boom")
    def boom():
        raise DuplicateCourseCodeException("Un cours avec le code INF4057 existe déjà.")

    r = TestClient(app).get("/boom")
    assert r.status_code == 409
    assert r.json() == {
        "error_code": "COURSE_CODE_ALREADY_EXISTS",
        "message": "Un cours avec le code INF4057 existe déjà.",
        "details": None,
    }


def test_error_format_for_validation_error():
    app = FastAPI()
    register_exception_handlers(app)

    @app.post("/courses")
    def create(payload: CourseCreate):
        return payload

    r = TestClient(app).post("/courses", json={"code": "X", "credits": 0})
    assert r.status_code == 422
    body = r.json()
    assert body["error_code"] == "VALIDATION_ERROR"
    assert isinstance(body["details"], list) and len(body["details"]) >= 1
    
def test_unknown_route_uses_uniform_error_format():
    app = FastAPI()
    register_exception_handlers(app)
    r = TestClient(app).get("/inexistant")
    assert r.status_code == 404
    assert r.json()["error_code"] == "HTTP_ERROR"


def test_unhandled_exception_returns_500_uniform_format():
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/crash")
    def crash():
        raise RuntimeError("boom")

    r = TestClient(app, raise_server_exceptions=False).get("/crash")
    assert r.status_code == 500
    assert r.json()["error_code"] == "INTERNAL_ERROR"