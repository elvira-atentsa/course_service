import logging
import uuid
from datetime import datetime, timezone

from app.core.exceptions import (
    CourseNotFoundException,
    ForbiddenException,
    InvalidEventException,
)
from app.core.security import CurrentUser, Role
from app.models.performance import CoursePerformance
from app.repositories.interfaces.course_repository import ICourseRepository
from app.repositories.interfaces.performance_repository import IPerformanceRepository
from app.schemas.performance import PerformanceEvent

logger = logging.getLogger("course_service")


def _aware(dt: datetime) -> datetime:
    """SQLite renvoie parfois des datetimes sans fuseau : on normalise en UTC."""
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


class CoursePerformanceService:
    def __init__(
        self,
        course_repo: ICourseRepository,
        performance_repo: IPerformanceRepository,
    ):
        self.course_repo = course_repo
        self.performance_repo = performance_repo

    # UC6 - lecture
    def get_performance(
        self,
        course_id: uuid.UUID,
        user: CurrentUser,
        student_filter: str | None = None,
    ) -> list[CoursePerformance]:
        course = self.course_repo.get_by_id(course_id)
        if course is None:
            raise CourseNotFoundException(f"Cours {course_id} introuvable.")

        if user.role == Role.STUDENT:
            if student_filter and student_filter != user.user_id:
                raise ForbiddenException(
                    "Un étudiant ne peut consulter que ses propres données."
                )
            student_filter = user.user_id
        elif user.role == Role.TEACHER:
            if course.teacher_id != user.user_id:
                raise ForbiddenException(
                    "Vous n'êtes pas l'enseignant affecté à ce cours."
                )
        elif user.role != Role.ADMIN:
            raise ForbiddenException()

        return self.performance_repo.list_by_course(course_id, student_filter)

    # UC6 - alimentation par événement (idempotente)
    def sync_from_event(self, event: PerformanceEvent) -> CoursePerformance | None:
        if self.course_repo.get_by_id(event.course_id) is None:
            raise InvalidEventException(
                f"Cours {event.course_id} inexistant : événement rejeté."
            )

        occurred_at = _aware(event.occurred_at)
        existing = self.performance_repo.get_by_course_and_student(
            event.course_id, event.student_id
        )

        if existing is None:
            perf = CoursePerformance(
                course_id=event.course_id,
                student_id=event.student_id,
                score_indicator=event.score_indicator,
                status_label=event.status_label,
                last_synced_at=occurred_at,
            )
            return self.performance_repo.upsert(perf)

        if occurred_at < _aware(existing.last_synced_at):
            logger.info("Événement obsolète ignoré (%s)", event.student_id)
            return None

        existing.sync_indicator(
            event.score_indicator, event.status_label, occurred_at
        )
        return self.performance_repo.upsert(existing)