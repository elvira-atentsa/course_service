import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.course import Course, CourseStatus
from app.repositories.interfaces.course_repository import ICourseRepository


class CourseRepository(ICourseRepository):
    def __init__(self, db: Session):
        self.db = db

    def create(self, course: Course) -> Course:
        self.db.add(course)
        self.db.commit()
        self.db.refresh(course)
        return course

    def get_by_id(self, course_id: uuid.UUID) -> Course | None:
        return self.db.get(Course, course_id)

    def get_by_code(self, code: str) -> Course | None:
        return self.db.scalar(select(Course).where(Course.code == code))

    def list_courses(
        self,
        *,
        code: str | None = None,
        level: str | None = None,
        teacher_id: str | None = None,
        status: CourseStatus | None = None,
        skip: int = 0,
        limit: int = 20,
    ) -> tuple[list[Course], int]:
        conditions = []
        if code:
            conditions.append(Course.code == code.strip().upper())
        if level:
            conditions.append(Course.level == level)
        if teacher_id:
            conditions.append(Course.teacher_id == teacher_id)
        if status:
            conditions.append(Course.status == status)

        total = self.db.scalar(
            select(func.count()).select_from(Course).where(*conditions)
        )
        items = self.db.scalars(
            select(Course)
            .where(*conditions)
            .order_by(Course.code)
            .offset(skip)
            .limit(limit)
        ).all()
        return list(items), total or 0

    def update(self, course: Course) -> Course:
        self.db.add(course)
        self.db.commit()
        self.db.refresh(course)
        return course