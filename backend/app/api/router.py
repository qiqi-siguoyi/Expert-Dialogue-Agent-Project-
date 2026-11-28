from fastapi import APIRouter

from app.api import (
    admin,
    admin_agents,
    admin_resources,
    admin_model,
    admin_usage,
    agents,
    attachments,
    auth,
    conversations,
    health,
    messages,
)

api_router = APIRouter(prefix="/api")
api_router.include_router(auth.router)
api_router.include_router(admin.router)
api_router.include_router(admin_agents.router)
api_router.include_router(admin_resources.router)
api_router.include_router(admin_model.router)
api_router.include_router(admin_usage.router)
api_router.include_router(agents.router)
api_router.include_router(conversations.router)
api_router.include_router(messages.router)
api_router.include_router(attachments.router)
root_health_router = APIRouter(prefix="/health")
root_health_router.include_router(health.router)
