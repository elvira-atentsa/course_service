import uuid
from abc import ABC, abstractmethod

from app.models.performance import CoursePerformance


class IPerformanceRepository(ABC):
    @abstractmethod
    def get_by_course_and_student(
        self, course_id: uuid.UUID, student_id: str
    ) -> CoursePerformance | None: ...

    @abstractmethod
    def list_by_course(
        self, course_id: uuid.UUID, student_id: str | None = None
    ) -> list[CoursePerformance]: ...

    @abstractmethod
    def upsert(self, performance: CoursePerformance) -> CoursePerformance: ...