import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.v1.dependencies import get_performance_service, get_teacher_client
from app.database.base import Base
from app.database.session import get_db
from app.integrations.event_consumer import PerformanceEventConsumer
from app.integrations.interfaces import ITeacherDirectoryClient
from app.main import app
from tests.conftest import auth_header

BODY = {"code": "INF101", "title": "Intro", "credits": 3, "hours": 30}


class AlwaysKnownTeacher(ITeacherDirectoryClient):
    def verify_teacher_exists(self, teacher_id):
        return True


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
    app.dependency_overrides[get_teacher_client] = lambda: AlwaysKnownTeacher()

    with TestClient(app) as c:
        admin = auth_header("ADMIN")
        course = c.post("/api/v1/courses", json=BODY, headers=admin).json()
        c.put(f"/api/v1/courses/{course['id']}/teacher",
            json={"teacher_id": "tch-1"}, headers=admin)

        # Alimentation via le consommateur (comme le ferait le bus)
        db = Session()
        consumer = PerformanceEventConsumer(
            next(iter([get_performance_service(db)]))
        )
        for stu, score in [("stu-1", 14), ("stu-2", 9)]:
            assert consumer.handle_event({
                "event_type": "grade.recorded",
                "course_id": course["id"],
                "student_id": stu,
                "score_indicator": score,
                "status_label": "EN_COURS",
                "occurred_at": "2026-11-28T16:30:00Z",
            })
        db.close()

        yield c, course["id"]
    app.dependency_overrides.clear()
    engine.dispose()


def url(course_id):
    return f"/api/v1/courses/{course_id}/performance"


def test_admin_sees_all(env):
    c, cid = env
    r = c.get(url(cid), headers=auth_header("ADMIN"))
    assert r.status_code == 200
    assert len(r.json()["items"]) == 2


def test_assigned_teacher_sees_all(env):
    c, cid = env
    r = c.get(url(cid), headers=auth_header("TEACHER", sub="tch-1"))
    assert r.status_code == 200 and len(r.json()["items"]) == 2


def test_other_teacher_gets_403(env):
    c, cid = env
    r = c.get(url(cid), headers=auth_header("TEACHER", sub="tch-99"))
    assert r.status_code == 403


def test_student_sees_only_self(env):
    c, cid = env
    r = c.get(url(cid), headers=auth_header("STUDENT", sub="stu-1"))
    items = r.json()["items"]
    assert r.status_code == 200
    assert [i["student_id"] for i in items] == ["stu-1"]


def test_student_asking_for_another_gets_403(env):
    c, cid = env
    r = c.get(url(cid), params={"student_id": "stu-2"},
            headers=auth_header("STUDENT", sub="stu-1"))
    assert r.status_code == 403


def test_service_role_gets_403(env):
    c, cid = env
    assert c.get(url(cid), headers=auth_header("SERVICE")).status_code == 403


def test_unknown_course_gets_404(env):
    c, _ = env
    r = c.get(url("00000000-0000-0000-0000-000000000000"),
            headers=auth_header("ADMIN"))
    assert r.status_code == 404


def test_no_token_gets_401(env):
    c, cid = env
    assert c.get(url(cid)).status_code == 401