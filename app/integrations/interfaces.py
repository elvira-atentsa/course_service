from abc import ABC, abstractmethod


class ITeacherDirectoryClient(ABC):
    @abstractmethod
    def verify_teacher_exists(self, teacher_id: str) -> bool:
        """True si l'enseignant existe, False sinon.

        Lève TeacherServiceUnavailableException si le référentiel
        ne répond pas (timeout, erreur réseau, erreur 5xx).
        """