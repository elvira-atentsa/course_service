import uuid

from fastapi import APIRouter, Depends, Query

from app.api.v1.dependencies import get_performance_service
from app.core.security import CurrentUser, Role, require_roles
from app.schemas.course import ErrorResponse
from app.schemas.performance import CoursePerformanceListResponse, PerformanceItem
from app.services.performance_service import CoursePerformanceService

router = APIRouter(prefix="/courses", tags=["Performance"])


@router.get(
    "/{course_id}/performance",
    response_model=CoursePerformanceListResponse,
    summary="UC6 - Indicateurs de performance d'un cours",
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
)

def get_course_performance(
    course_id: uuid.UUID,
    student_id: str | None = Query(default=None),
    user: CurrentUser = Depends(require_roles(Role.ADMIN, Role.TEACHER, Role.STUDENT)),
    service: CoursePerformanceService = Depends(get_performance_service),
):
    items = service.get_performance(course_id, user, student_id)
    return CoursePerformanceListResponse(
        course_id=course_id,
        items=[PerformanceItem.model_validate(i) for i in items],
    )