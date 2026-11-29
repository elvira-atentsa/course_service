import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.base import Base
from app.models import Course, CoursePerformance, CourseStatus
from app.repositories.implementations.course_repository import CourseRepository
from app.repositories.implementations.performance_repository import PerformanceRepository


@pytest.fixture()
def db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()
    engine.dispose()


@pytest.fixture()
def repo(db):
    return CourseRepository(db)


def new_course(code, **kw):
    data = dict(code=code, title=f"Cours {code}", credits=3, hours=30)
    data.update(kw)
    return Course(**data)


def test_create_and_get(repo):
    c = repo.create(new_course("INF101"))
    assert repo.get_by_id(c.id).code == "INF101"
    assert repo.get_by_code("INF101").id == c.id
    assert repo.get_by_code("NOPE") is None
    assert repo.get_by_id(uuid.uuid4()) is None


def test_list_with_filters_and_pagination(repo):
    repo.create(new_course("INF101", level="L1"))
    repo.create(new_course("INF301", level="L3", teacher_id="tch-1"))
    repo.create(new_course("INF302", level="L3", status=CourseStatus.INACTIVE))
    repo.create(new_course("MAT201", level="L2"))

    items, total = repo.list_courses()
    assert total == 4
    assert [c.code for c in items] == ["INF101", "INF301", "INF302", "MAT201"]

    items, total = repo.list_courses(level="L3")
    assert total == 2

    items, total = repo.list_courses(teacher_id="tch-1")
    assert [c.code for c in items] == ["INF301"]

    items, total = repo.list_courses(status=CourseStatus.INACTIVE)
    assert [c.code for c in items] == ["INF302"]

    # Pagination : total inchangé, page limitée
    items, total = repo.list_courses(skip=1, limit=2)
    assert total == 4
    assert [c.code for c in items] == ["INF301", "INF302"]


def test_list_empty_is_not_an_error(repo):
    items, total = repo.list_courses(level="M2")
    assert items == [] and total == 0


def test_update(repo):
    c = repo.create(new_course("INF101"))
    c.update_details(title="Titre modifié")
    c.assign_teacher("tch-9")
    repo.update(c)
    reloaded = repo.get_by_id(c.id)
    assert reloaded.title == "Titre modifié"
    assert reloaded.teacher_id == "tch-9"


def test_performance_repository(db, repo):
    c = repo.create(new_course("INF101"))
    perf_repo = PerformanceRepository(db)

    assert perf_repo.get_by_course_and_student(c.id, "stu-1") is None

    perf_repo.upsert(CoursePerformance(course_id=c.id, student_id="stu-1", status_label="EN_COURS"))
    perf_repo.upsert(CoursePerformance(course_id=c.id, student_id="stu-2"))

    assert len(perf_repo.list_by_course(c.id)) == 2
    only = perf_repo.list_by_course(c.id, student_id="stu-1")
    assert len(only) == 1 and only[0].status_label == "EN_COURS"