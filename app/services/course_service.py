import uuid

from app.core.exceptions import CourseNotFoundException, DuplicateCourseCodeException
from app.models.course import Course, CourseStatus
from app.repositories.interfaces.course_repository import ICourseRepository
from app.schemas.course import CourseCreate, CourseUpdate
from app.core.exceptions import InvalidTeacherException
from app.integrations.interfaces import ITeacherDirectoryClient

class CourseManagementService:
    def __init__(
        self,
        course_repo: ICourseRepository,
        teacher_client: ITeacherDirectoryClient,
    ):
        self.course_repo = course_repo
        self.teacher_client = teacher_client
    # UC1
    def create_course(self, payload: CourseCreate) -> Course:
        if self.course_repo.get_by_code(payload.code):
            raise DuplicateCourseCodeException(
                f"Un cours avec le code {payload.code} existe déjà."
            )
        course = Course(**payload.model_dump())
        return self.course_repo.create(course)

    # UC2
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
        return self.course_repo.list_courses(
            code=code,
            level=level,
            teacher_id=teacher_id,
            status=status,
            skip=skip,
            limit=limit,
        )

    # UC3
    def get_course_details(self, course_id: uuid.UUID) -> Course:
        course = self.course_repo.get_by_id(course_id)
        if course is None:
            raise CourseNotFoundException(f"Cours {course_id} introuvable.")
        return course

    # UC4
    def update_course(self, course_id: uuid.UUID, payload: CourseUpdate) -> Course:
        course = self.get_course_details(course_id)  # 404 si absent
        changes = payload.model_dump(exclude_unset=True)

        if not changes:  # A2 : aucune modification
            return course

        new_code = changes.pop("code", None)
        if new_code is not None and new_code != course.code:
            other = self.course_repo.get_by_code(new_code)
            if other is not None and other.id != course.id:
                raise DuplicateCourseCodeException(
                    f"Le code {new_code} est déjà attribué à un autre cours."
                )
            course.code = new_code

        new_status = changes.pop("status", None)
        if new_status is not None:
            course.activate() if new_status == CourseStatus.ACTIVE else course.deactivate()

        course.update_details(**changes)
        return self.course_repo.update(course)
        # UC5
    def assign_teacher(self, course_id: uuid.UUID, teacher_id: str) -> Course:
        course = self.get_course_details(course_id)  # 404 si absent

        # Remplacer par le même enseignant : rien à faire (idempotent)
        if course.teacher_id == teacher_id:
            return course

        if not self.teacher_client.verify_teacher_exists(teacher_id):
            raise InvalidTeacherException(
                f"L'enseignant {teacher_id} n'est pas reconnu."
            )

        course.assign_teacher(teacher_id)
        return self.course_repo.update(course)
    
        # UC7
    def get_course_summary(self, course_id: uuid.UUID) -> Course:
        """Résumé pour un autre service. Un cours inactif est retourné tel quel :
        c'est au service appelant de décider quoi en faire."""
        return self.get_course_details(course_id)  # 404 si absent
