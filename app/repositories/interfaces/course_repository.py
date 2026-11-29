import uuid
from abc import ABC, abstractmethod

from app.models.course import Course, CourseStatus


class ICourseRepository(ABC):
    @abstractmethod
    def create(self, course: Course) -> Course: ...

    @abstractmethod
    def get_by_id(self, course_id: uuid.UUID) -> Course | None: ...

    @abstractmethod
    def get_by_code(self, code: str) -> Course | None: ...

    @abstractmethod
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
        """Retourne (cours de la page, total correspondant aux filtres)."""

    @abstractmethod
    def update(self, course: Course) -> Course: ...