import uuid

import pytest

from app.models.course import Course, CourseStatus
from app.repositories.interfaces.course_repository import ICourseRepository
from app.schemas.course import CourseCreate, CourseUpdate
from app.services.course_service import CourseManagementService
from app.core.exceptions import (
    CourseNotFoundException,
    DuplicateCourseCodeException,
    InvalidTeacherException,
    TeacherServiceUnavailableException,
)
from app.integrations.interfaces import ITeacherDirectoryClient


class FakeTeacherClient(ITeacherDirectoryClient):
    def __init__(self, known=("tch-1", "tch-2"), down=False):
        self.known = set(known)
        self.down = down
        self.calls = 0

    def verify_teacher_exists(self, teacher_id):
        self.calls += 1
        if self.down:
            raise TeacherServiceUnavailableException()
        return teacher_id in self.known
    
class FakeCourseRepository(ICourseRepository):
    def __init__(self):
        self.store: dict[uuid.UUID, Course] = {}

    def create(self, course):
        course.id = course.id or uuid.uuid4()
        course.status = course.status or CourseStatus.ACTIVE
        self.store[course.id] = course
        return course

    def get_by_id(self, course_id):
        return self.store.get(course_id)

    def get_by_code(self, code):
        return next((c for c in self.store.values() if c.code == code), None)

    def list_courses(self, *, code=None, level=None, teacher_id=None,
                    status=None, skip=0, limit=20):
        items = [c for c in self.store.values()
                if (not level or c.level == level)]
        return items[skip: skip + limit], len(items)

    def update(self, course):
        self.store[course.id] = course
        return course


@pytest.fixture()
def teacher_client():
    return FakeTeacherClient()


@pytest.fixture()
def service(teacher_client):
    return CourseManagementService(FakeCourseRepository(), teacher_client)


def payload(**kw):
    data = dict(code="INF101", title="Intro", credits=3, hours=30)
    data.update(kw)
    return CourseCreate(**data)


def test_create_course(service):
    c = service.create_course(payload())
    assert c.code == "INF101"
    assert c.status == CourseStatus.ACTIVE


def test_create_duplicate_code_raises(service):
    service.create_course(payload())
    with pytest.raises(DuplicateCourseCodeException):
        service.create_course(payload())


def test_get_unknown_course_raises(service):
    with pytest.raises(CourseNotFoundException):
        service.get_course_details(uuid.uuid4())


def test_update_is_partial(service):
    c = service.create_course(payload(level="L1"))
    updated = service.update_course(c.id, CourseUpdate(title="Nouveau"))
    assert updated.title == "Nouveau"
    assert updated.level == "L1"
    assert updated.credits == 3


def test_update_without_changes_returns_course(service):
    c = service.create_course(payload())
    assert service.update_course(c.id, CourseUpdate()).id == c.id


def test_update_code_already_used_raises(service):
    service.create_course(payload(code="INF101"))
    other = service.create_course(payload(code="INF102"))
    with pytest.raises(DuplicateCourseCodeException):
        service.update_course(other.id, CourseUpdate(code="INF101"))


def test_update_status_to_inactive(service):
    c = service.create_course(payload())
    updated = service.update_course(c.id, CourseUpdate(status=CourseStatus.INACTIVE))
    assert updated.status == CourseStatus.INACTIVE
    
def test_assign_teacher_first_time(service):
    c = service.create_course(payload())
    updated = service.assign_teacher(c.id, "tch-1")
    assert updated.teacher_id == "tch-1"


def test_assign_teacher_replaces_existing(service):
    c = service.create_course(payload())
    service.assign_teacher(c.id, "tch-1")
    updated = service.assign_teacher(c.id, "tch-2")
    assert updated.teacher_id == "tch-2"


def test_assign_same_teacher_does_not_call_directory(service, teacher_client):
    c = service.create_course(payload())
    service.assign_teacher(c.id, "tch-1")
    service.assign_teacher(c.id, "tch-1")
    assert teacher_client.calls == 1


def test_assign_unknown_teacher_raises_and_keeps_course(service):
    c = service.create_course(payload())
    with pytest.raises(InvalidTeacherException):
        service.assign_teacher(c.id, "inconnu")
    assert c.teacher_id is None


def test_assign_when_directory_down_raises_503(service, teacher_client):
    c = service.create_course(payload())
    teacher_client.down = True
    with pytest.raises(TeacherServiceUnavailableException):
        service.assign_teacher(c.id, "tch-1")
    assert c.teacher_id is None


def test_assign_teacher_unknown_course(service):
    with pytest.raises(CourseNotFoundException):
        service.assign_teacher(uuid.uuid4(), "tch-1")