from fastapi import APIRouter

from app.api.v1.endpoints import courses, performance

api_router = APIRouter()
api_router.include_router(courses.router)
api_router.include_router(performance.router)