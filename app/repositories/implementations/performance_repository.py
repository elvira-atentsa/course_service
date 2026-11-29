import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.performance import CoursePerformance
from app.repositories.interfaces.performance_repository import IPerformanceRepository


class PerformanceRepository(IPerformanceRepository):
    def __init__(self, db: Session):
        self.db = db

    def get_by_course_and_student(
        self, course_id: uuid.UUID, student_id: str
    ) -> CoursePerformance | None:
        return self.db.scalar(
            select(CoursePerformance).where(
                CoursePerformance.course_id == course_id,
                CoursePerformance.student_id == student_id,
            )
        )

    def list_by_course(
        self, course_id: uuid.UUID, student_id: str | None = None
    ) -> list[CoursePerformance]:
        stmt = select(CoursePerformance).where(CoursePerformance.course_id == course_id)
        if student_id:
            stmt = stmt.where(CoursePerformance.student_id == student_id)
        return list(self.db.scalars(stmt.order_by(CoursePerformance.student_id)).all())

    def upsert(self, performance: CoursePerformance) -> CoursePerformance:
        self.db.add(performance)
        self.db.commit()
        self.db.refresh(performance)
        return performance