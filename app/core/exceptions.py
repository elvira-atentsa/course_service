from typing import Any


class AppException(Exception):
    """Base des erreurs métier, traduites en réponse HTTP uniforme."""

    status_code: int = 500
    error_code: str = "INTERNAL_ERROR"
    message: str = "Erreur interne du service."

    def __init__(self, message: str | None = None, details: Any = None):
        self.message = message or self.message
        self.details = details
        super().__init__(self.message)


class CourseNotFoundException(AppException):
    status_code = 404
    error_code = "COURSE_NOT_FOUND"
    message = "Cours introuvable."


class DuplicateCourseCodeException(AppException):
    status_code = 409
    error_code = "COURSE_CODE_ALREADY_EXISTS"
    message = "Ce code de cours existe déjà."


class InvalidTeacherException(AppException):
    status_code = 400
    error_code = "INVALID_TEACHER"
    message = "Référence enseignant invalide."


class TeacherServiceUnavailableException(AppException):
    status_code = 503
    error_code = "TEACHER_SERVICE_UNAVAILABLE"
    message = "Le référentiel des enseignants est indisponible."


class ForbiddenException(AppException):
    status_code = 403
    error_code = "FORBIDDEN"
    message = "Accès refusé."


class UnauthorizedException(AppException):
    status_code = 401
    error_code = "UNAUTHORIZED"
    message = "Authentification requise ou jeton invalide."

class InvalidEventException(AppException):
    status_code = 422
    error_code = "INVALID_EVENT"
    message = "Événement invalide."