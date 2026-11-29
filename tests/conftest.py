from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.core.config import settings


@pytest.fixture(autouse=True)
def _no_kafka(monkeypatch):
    """Les tests ne doivent jamais démarrer de consommateur Kafka."""
    monkeypatch.setattr(settings, "kafka_enabled", False)


def make_token(role: str = "ADMIN", sub: str = "user-1", expires_in: int = 3600) -> str:
    payload = {
        "sub": sub,
        "role": role,
        "exp": datetime.now(timezone.utc) + timedelta(seconds=expires_in),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def auth_header(role: str = "ADMIN", **kw) -> dict:
    return {"Authorization": f"Bearer {make_token(role, **kw)}"}