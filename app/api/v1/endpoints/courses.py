import uuid

from fastapi import APIRouter, Depends, Query, status

from app.api.v1.dependencies import get_course_service
from app.models.course import CourseStatus
from app.schemas.course import (
    CourseCreate,
    CourseListResponse,
    CourseResponse,
    CourseSummaryResponse,
    CourseUpdate,
    ErrorResponse,
    TeacherAssignmentRequest,
)
from app.services.course_service import CourseManagementService
from app.core.security import CurrentUser, Role, get_current_user, require_roles

router = APIRouter(prefix="/courses", tags=["Courses"])


@router.post(
    "",
    response_model=CourseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="UC1 - Créer un cours",
    responses={409: {"model": ErrorResponse}},
)
def create_course(
    payload: CourseCreate,
    _user: CurrentUser = Depends(require_roles(Role.ADMIN)),
    service: CourseManagementService = Depends(get_course_service),
):
    return service.create_course(payload)


@router.get(
    "",
    response_model=CourseListResponse,
    summary="UC2 - Lister les cours (pagination + filtres)",
)
def list_courses(
    code: str | None = Query(default=None),
    level: str | None = Query(default=None),
    teacher_id: str | None = Query(default=None),
    status_filter: CourseStatus | None = Query(default=None, alias="status"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    _user: CurrentUser = Depends(get_current_user),
    service: CourseManagementService = Depends(get_course_service),
):
    items, total = service.list_courses(
        code=code,
        level=level,
        teacher_id=teacher_id,
        status=status_filter,
        skip=skip,
        limit=limit,
    )
    return CourseListResponse(items=items, total=total, skip=skip, limit=limit)


@router.get(
    "/{course_id}",
    response_model=CourseResponse,
    summary="UC3 - Détails d'un cours",
    responses={404: {"model": ErrorResponse}},
)
def get_course(
    course_id: uuid.UUID,
    _user: CurrentUser = Depends(get_current_user),
    service: CourseManagementService = Depends(get_course_service),
):
    return service.get_course_details(course_id)


@router.patch(
    "/{course_id}",
    response_model=CourseResponse,
    summary="UC4 - Modifier un cours (partiel)",
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
)
def update_course(
    course_id: uuid.UUID,
    payload: CourseUpdate,
    _user: CurrentUser = Depends(require_roles(Role.ADMIN)),
    service: CourseManagementService = Depends(get_course_service),
):
    return service.update_course(course_id, payload)

@router.put(
    "/{course_id}/teacher",
    response_model=CourseResponse,
    summary="UC5 - Affecter ou remplacer l'enseignant responsable",
    responses={
        400: {"model": ErrorResponse},
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
def assign_teacher(
    course_id: uuid.UUID,
    payload: TeacherAssignmentRequest,
    _user: CurrentUser = Depends(require_roles(Role.ADMIN)),
    service: CourseManagementService = Depends(get_course_service),
):
    return service.assign_teacher(course_id, payload.teacher_id)

@router.get(
    "/{course_id}/summary",
    response_model=CourseSummaryResponse,
    summary="UC7 - Résumé d'un cours pour les autres services",
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
)
def get_course_summary(
    course_id: uuid.UUID,
    _user: CurrentUser = Depends(require_roles(Role.SERVICE)),
    service: CourseManagementService = Depends(get_course_service),
):
    return service.get_course_summary(course_id)