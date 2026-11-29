import logging

from pydantic import ValidationError

from app.core.exceptions import AppException
from app.schemas.performance import PerformanceEvent
from app.services.performance_service import CoursePerformanceService

logger = logging.getLogger("course_service")


class PerformanceEventConsumer:
    def __init__(self, performance_service: CoursePerformanceService):
        self.performance_service = performance_service

    def handle_event(self, raw_event: dict) -> bool:
        """Traite un événement brut. Retourne True si la base a été mise à jour.

        Ne lève jamais d'exception : un message invalide ne doit pas bloquer
        le consommateur (il est journalisé, puis écarté).
        """
        try:
            event = PerformanceEvent.model_validate(raw_event)
        except ValidationError as exc:
            logger.warning("Événement invalide écarté : %s", exc.error_count())
            return False

        try:
            return self.performance_service.sync_from_event(event) is not None
        except AppException as exc:
            logger.warning("Événement rejeté : %s", exc.message)
            return False