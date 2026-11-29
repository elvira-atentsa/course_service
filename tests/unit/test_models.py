import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.database.base import Base
from app.models import Course, CoursePerformance, CourseStatus


@pytest.fixture()
def db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()
    engine.dispose()


def make_course(code="INF4057", **kw):
    data = dict(code=code, title="Microservices", credits=6, hours=45)
    data.update(kw)
    return Course(**data)


def test_create_course_defaults(db):
    c = make_course()
    db.add(c)
    db.commit()
    assert c.id is not None
    assert c.status == CourseStatus.ACTIVE
    assert c.teacher_id is None
    assert c.created_at is not None


def test_code_must_be_unique(db):
    db.add(make_course())
    db.commit()
    db.add(make_course())
    with pytest.raises(IntegrityError):
        db.commit()


def test_credits_must_be_positive(db):
    db.add(make_course(credits=0))
    with pytest.raises(IntegrityError):
        db.commit()


def test_domain_methods(db):
    c = make_course(level="L3")
    c.assign_teacher("tch-001")
    c.update_details(title="Nouveau titre", capacity=50)
    c.deactivate()
    assert c.teacher_id == "tch-001"
    assert c.title == "Nouveau titre"
    assert c.level == "L3"  # inchangé (modification partielle)
    assert c.status == CourseStatus.INACTIVE


def test_performance_unique_per_course_student(db):
    c = make_course()
    db.add(c)
    db.commit()
    db.add(CoursePerformance(course_id=c.id, student_id="stu-1"))
    db.commit()
    db.add(CoursePerformance(course_id=c.id, student_id="stu-1"))
    with pytest.raises(IntegrityError):
        db.commit()