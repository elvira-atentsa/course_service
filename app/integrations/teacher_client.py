from urllib.parse import quote

import httpx

from app.core.config import settings
from app.core.exceptions import TeacherServiceUnavailableException
from app.integrations.interfaces import ITeacherDirectoryClient


class TeacherClient(ITeacherDirectoryClient):
    def __init__(self, base_url: str | None = None, timeout: float | None = None):
        self.base_url = (base_url or settings.teacher_service_url).rstrip("/")
        self.timeout = timeout or settings.teacher_service_timeout

    def verify_teacher_exists(self, teacher_id: str) -> bool:
        # quote() empêche qu'un teacher_id malveillant modifie le chemin de l'URL
        url = f"{self.base_url}/api/v1/teachers/{quote(teacher_id, safe='')}"
        try:
            response = httpx.get(url, timeout=self.timeout)
        except httpx.HTTPError:
            # timeout, connexion refusée, erreur réseau...
            raise TeacherServiceUnavailableException()

        if response.status_code == 200:
            return True
        if response.status_code == 404:
            return False
        # tout autre statut (5xx, 401...) : on ne peut pas conclure
        raise TeacherServiceUnavailableException()