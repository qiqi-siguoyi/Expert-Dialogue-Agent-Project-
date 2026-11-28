from fastapi import APIRouter

from app.api import auth, health

api_router = APIRouter(prefix="/api")
api_router.include_router(auth.router)
root_health_router = APIRouter(prefix="/health")
root_health_router.include_router(health.router)
