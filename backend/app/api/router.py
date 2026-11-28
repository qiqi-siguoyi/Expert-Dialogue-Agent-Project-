from fastapi import APIRouter

from app.api import health

api_router = APIRouter(prefix="/api")
root_health_router = APIRouter(prefix="/health")
root_health_router.include_router(health.router)
