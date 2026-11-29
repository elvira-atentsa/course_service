import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.core.exceptions import (
    CourseNotFoundException,
    ForbiddenException,
    InvalidEventException,
)
from app.core.security import CurrentUser, Role
from app.models.course import Course
from app.models.performance import CoursePerformance
from app.repositories.interfaces.course_repository import ICourseRepository
from app.repositories.interfaces.performance_repository import IPerformanceRepository
from app.schemas.performance import PerformanceEvent
from app.services.performance_service import CoursePerformanceService


class FakeCourseRepo(ICourseRepository):
    def __init__(self):
        self.store = {}

    def create(self, course): self.store[course.id] = course; return course
    def get_by_id(self, course_id): return self.store.get(course_id)
    def get_by_code(self, code): return None
    def list_courses(self, **kw): return [], 0
    def update(self, course): return course


class FakePerfRepo(IPerformanceRepository):
    def __init__(self):
        self.rows = {}

    def get_by_course_and_student(self, course_id, student_id):
        return self.rows.get((course_id, student_id))

    def list_by_course(self, course_id, student_id=None):
        return [p for (c, s), p in self.rows.items()
                if c == course_id and (student_id is None or s == student_id)]

    def upsert(self, performance):
        self.rows[(performance.course_id, performance.student_id)] = performance
        return performance


NOW = datetime(2026, 11, 28, 16, 30, tzinfo=timezone.utc)


@pytest.fixture()
def setup():
    courses, perfs = FakeCourseRepo(), FakePerfRepo()
    course = Course(id=uuid.uuid4(), code="INF101", title="T", credits=3,
                    hours=30, teacher_id="tch-1")
    courses.create(course)
    return CoursePerformanceService(courses, perfs), perfs, course


def event(course, student="stu-1", score=12, when=NOW, label="EN_COURS"):
    return PerformanceEvent(
        event_type="grade.recorded", course_id=course.id, student_id=student,
        score_indicator=score, status_label=label, occurred_at=when,
    )


def user(role, uid="x"):
    return CurrentUser(user_id=uid, role=role)


# --- Alimentation ---

def test_event_creates_then_updates(setup):
    svc, perfs, course = setup
    svc.sync_from_event(event(course, score=12))
    svc.sync_from_event(event(course, score=15, when=NOW + timedelta(hours=1)))
    rows = perfs.list_by_course(course.id)
    assert len(rows) == 1 and rows[0].score_indicator == 15


def test_replaying_same_event_is_idempotent(setup):
    svc, perfs, course = setup
    e = event(course)
    svc.sync_from_event(e)
    svc.sync_from_event(e)
    assert len(perfs.list_by_course(course.id)) == 1


def test_older_event_is_ignored(setup):
    svc, perfs, course = setup
    svc.sync_from_event(event(course, score=15, when=NOW))
    result = svc.sync_from_event(event(course, score=5, when=NOW - timedelta(days=1)))
    assert result is None
    assert perfs.list_by_course(course.id)[0].score_indicator == 15


def test_event_for_unknown_course_is_rejected(setup):
    svc, _, _ = setup
    ghost = Course(id=uuid.uuid4(), code="X", title="T", credits=1, hours=1)
    with pytest.raises(InvalidEventException):
        svc.sync_from_event(event(ghost))


# --- Lecture et droits ---

def test_admin_sees_everyone(setup):
    svc, _, course = setup
    svc.sync_from_event(event(course, "stu-1"))
    svc.sync_from_event(event(course, "stu-2"))
    assert len(svc.get_performance(course.id, user(Role.ADMIN))) == 2


def test_assigned_teacher_sees_everyone(setup):
    svc, _, course = setup
    svc.sync_from_event(event(course, "stu-1"))
    assert len(svc.get_performance(course.id, user(Role.TEACHER, "tch-1"))) == 1


def test_other_teacher_is_forbidden(setup):
    svc, _, course = setup
    with pytest.raises(ForbiddenException):
        svc.get_performance(course.id, user(Role.TEACHER, "tch-99"))


def test_student_sees_only_own_data(setup):
    svc, _, course = setup
    svc.sync_from_event(event(course, "stu-1"))
    svc.sync_from_event(event(course, "stu-2"))
    rows = svc.get_performance(course.id, user(Role.STUDENT, "stu-1"))
    assert [r.student_id for r in rows] == ["stu-1"]


def test_student_cannot_request_someone_else(setup):
    svc, _, course = setup
    with pytest.raises(ForbiddenException):
        svc.get_performance(course.id, user(Role.STUDENT, "stu-1"), "stu-2")


def test_service_role_is_forbidden(setup):
    svc, _, course = setup
    with pytest.raises(ForbiddenException):
        svc.get_performance(course.id, user(Role.SERVICE))


def test_unknown_course_raises_404(setup):
    svc, _, _ = setup
    with pytest.raises(CourseNotFoundException):
        svc.get_performance(uuid.uuid4(), user(Role.ADMIN))