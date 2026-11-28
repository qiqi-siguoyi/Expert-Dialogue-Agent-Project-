from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router, root_health_router
from app.core.config import Settings, get_settings
from app.core.database import create_engine_and_sessionmaker
from app.core.minio_storage import MinioStorage
from app.services.model import ChatModel, MockChatModel
from app.services.model_gateway import FixedModelGateway, load_runtime_model
from app.services.storage import DocumentQueue, ObjectStorage
from app.services.task_queue import ArqDocumentQueue


def create_app(
    settings: Settings | None = None,
    *,
    redis_client: Any | None = None,
    model_client: ChatModel | None = None,
    storage: ObjectStorage | None = None,
    document_queue: DocumentQueue | None = None,
) -> FastAPI:
    app_settings = settings or get_settings()
    app_redis = redis_client
    mock_model = (
        MockChatModel()
        if model_client is None and app_settings.deepseek_mock
        else None
    )
    app_model = model_client or mock_model
    app_storage = storage if storage is not None else MinioStorage(app_settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine, sessionmaker = create_engine_and_sessionmaker(
            app_settings.database_url
        )
        app.state.settings = app_settings
        app.state.engine = engine
        app.state.sessionmaker = sessionmaker
        app.state.model = app_model
        app.state.storage = app_storage
        await app.state.storage.ensure_bucket()
        owned_arq_pool = None
        if document_queue is not None:
            app.state.document_queue = document_queue
        else:
            from arq import create_pool
            from arq.connections import RedisSettings

            owned_arq_pool = await create_pool(
                RedisSettings.from_dsn(app_settings.redis_url)
            )
            app.state.document_queue = ArqDocumentQueue(owned_arq_pool)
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
        from app.services.bootstrap import ensure_bootstrap_admin

        async with sessionmaker() as session:
            await ensure_bootstrap_admin(session, app_settings)
        from app.services.agent_registry import ensure_default_resources

        async with sessionmaker() as session:
            await ensure_default_resources(session)
            await session.commit()
        from app.services.system_settings import ensure_system_settings

        async with sessionmaker() as session:
            await ensure_system_settings(session)
            await session.commit()
        from app.core.secrets import SecretCipher
        from app.services.model_gateway import import_legacy_model_key

        async with sessionmaker() as session:
            await import_legacy_model_key(
                session,
                SecretCipher(app_settings.secret_encryption_key),
                app_settings,
            )

        async def model_factory() -> ChatModel:
            if app_model is not None:
                return app_model
            async with app.state.sessionmaker() as session:
                runtime = await load_runtime_model(
                    session,
                    SecretCipher(app_settings.secret_encryption_key),
                )
            return FixedModelGateway(runtime)

        app.state.model_factory = model_factory
        yield
        if redis_client is None:
            await app.state.redis.aclose()
        if owned_arq_pool is not None:
            await owned_arq_pool.aclose()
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
