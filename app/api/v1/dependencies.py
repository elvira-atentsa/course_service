from fastapi import Depends
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.integrations.interfaces import ITeacherDirectoryClient
from app.integrations.teacher_client import TeacherClient
from app.repositories.implementations.course_repository import CourseRepository
from app.services.course_service import CourseManagementService


def get_teacher_client() -> ITeacherDirectoryClient:
    return TeacherClient()


def get_course_service(
    db: Session = Depends(get_db),
    teacher_client: ITeacherDirectoryClient = Depends(get_teacher_client),
) -> CourseManagementService:
    return CourseManagementService(CourseRepository(db), teacher_client)

from app.repositories.implementations.performance_repository import PerformanceRepository
from app.services.performance_service import CoursePerformanceService


def get_performance_service(
    db: Session = Depends(get_db),
) -> CoursePerformanceService:
    return CoursePerformanceService(CourseRepository(db), PerformanceRepository(db))