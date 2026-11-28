from fastapi import APIRouter

from app.api import admin, attachments, auth, conversations, health, messages

api_router = APIRouter(prefix="/api")
api_router.include_router(auth.router)
api_router.include_router(admin.router)
api_router.include_router(conversations.router)
api_router.include_router(messages.router)
api_router.include_router(attachments.router)
root_health_router = APIRouter(prefix="/health")
root_health_router.include_router(health.router)
