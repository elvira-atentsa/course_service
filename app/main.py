import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

# --- Vos imports internes ---
import app.models  # noqa: F401  (enregistre les modèles, doit être importé tôt)
from app.api.enrollment_routes import router as enrollment_router
from app.api.v1.router import api_router
from app.core.config import settings
from app.core.handlers import register_exception_handlers
from app.database.session import get_db
from app.integrations.eureka_client import start_eureka_client
from app.integrations.kafka_consumer import start_kafka_consumer

logging.basicConfig(level=logging.INFO)

# --- Gestion du cycle de vie ---
@asynccontextmanager
async def lifespan(_: FastAPI):
    runner = thread = None
    eureka_stop = eureka_task = None
    
    if settings.kafka_enabled:
        runner, thread = start_kafka_consumer()
        
    if settings.eureka_enabled:
        eureka_stop, eureka_task = await start_eureka_client()
        
    yield
    
    if eureka_stop is not None and eureka_task is not None:
        eureka_stop.set()
        await eureka_task
        
    if runner is not None:
        runner.stop()
        thread.join(timeout=10)

# --- Initialisation de l'application ---
app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Microservice de gestion des cours (course_db).",
    lifespan=lifespan,
)

# --- Enregistrement des gestionnaires et des routes ---
register_exception_handlers(app)
app.include_router(api_router, prefix=settings.api_v1_prefix)
app.include_router(enrollment_router) # <-- Placé ici, après les imports

# --- Endpoint de santé ---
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
