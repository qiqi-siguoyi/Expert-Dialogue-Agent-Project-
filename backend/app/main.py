from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router, root_health_router
from app.core.config import Settings, get_settings
from app.core.database import create_engine_and_sessionmaker
from app.services.model import ChatModel, build_model_client


def create_app(
    settings: Settings | None = None,
    *,
    redis_client: Any | None = None,
    model_client: ChatModel | None = None,
) -> FastAPI:
    app_settings = settings or get_settings()
    app_redis = redis_client
    app_model = (
        model_client
        if model_client is not None
        else build_model_client(app_settings)
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine, sessionmaker = create_engine_and_sessionmaker(
            app_settings.database_url
        )
        app.state.settings = app_settings
        app.state.engine = engine
        app.state.sessionmaker = sessionmaker
        app.state.model = app_model
        if app_redis is not None:
            app.state.redis = app_redis
        else:
            from redis.asyncio import from_url

            app.state.redis = from_url(
                app_settings.redis_url, decode_responses=True
            )
        if app_settings.auto_create_tables:
            from app.models.base import Base

            async with engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)
        yield
        if redis_client is None:
            await app.state.redis.aclose()
        await engine.dispose()

    app = FastAPI(
        title=app_settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def validate_origin(request: Request, call_next):
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            origin = request.headers.get("origin")
            if origin and origin not in app_settings.cors_origin_list:
                return JSONResponse(status_code=403, content={"detail": "非法来源"})
        return await call_next(request)

    app.include_router(root_health_router)
    app.include_router(api_router)
    return app


app = create_app()
