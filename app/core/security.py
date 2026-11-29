import enum
from dataclasses import dataclass

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import settings
from app.core.exceptions import ForbiddenException, UnauthorizedException


class Role(str, enum.Enum):
    ADMIN = "ADMIN"
    TEACHER = "TEACHER"
    STUDENT = "STUDENT"
    SERVICE = "SERVICE"  # appel inter-services


@dataclass(frozen=True)
class CurrentUser:
    user_id: str
    role: Role


# auto_error=False : nous renvoyons notre propre erreur 401 au format uniforme
bearer_scheme = HTTPBearer(auto_error=False)


def decode_token(token: str) -> CurrentUser:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "role", "exp"]},
        )
        return CurrentUser(user_id=str(payload["sub"]), role=Role(payload["role"]))
    except (jwt.PyJWTError, ValueError):
        # jeton expiré, signature fausse, claim manquant ou rôle inconnu
        raise UnauthorizedException()


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> CurrentUser:
    if credentials is None:
        raise UnauthorizedException()
    return decode_token(credentials.credentials)


def require_roles(*allowed: Role):
    """Fabrique une dépendance qui n'accepte que les rôles listés."""

    def checker(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in allowed:
            raise ForbiddenException()
        return user

    return checker