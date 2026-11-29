from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

import app.models  # noqa: F401  (enregistre les modèles)
from app.core.config import settings
from app.database.session import get_db
from app.core.handlers import register_exception_handlers
from app.api.v1.router import api_router
from app.integrations.kafka_consumer import start_kafka_consumer
import logging

logging.basicConfig(level=logging.INFO)
@asynccontextmanager
async def lifespan(_: FastAPI):
    runner = thread = None
    if settings.kafka_enabled:
        runner, thread = start_kafka_consumer()
    yield
    if runner is not None:
        runner.stop()
        thread.join(timeout=10)

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Microservice de gestion des cours (course_db).",
    lifespan=lifespan,
)
register_exception_handlers(app)
app.include_router(api_router, prefix=settings.api_v1_prefix)

@app.get("/health", tags=["Supervision"])
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse(
            status_code=503,
            content={"status": "unavailable", "database": "down"},
        )
    return {"status": "ok", "service": settings.app_name, "database": "up"}