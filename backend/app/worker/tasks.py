import uuid

from arq.connections import RedisSettings
from redis.asyncio import from_url

from app.core.config import get_settings
from app.core.database import create_engine_and_sessionmaker
from app.core.minio_storage import MinioStorage
from app.core.secrets import SecretCipher
from app.services.documents import ingest_attachment
from app.services.memory import (
    compact_conversation,
    get_or_create_memory,
    load_recent_messages,
    needs_compaction,
)
from app.services.model_gateway import (
    FixedModelGateway,
    import_legacy_model_key,
    load_runtime_model,
)
from app.services.system_settings import ensure_system_settings


async def startup(ctx):
    settings = get_settings()
    engine, sessionmaker = create_engine_and_sessionmaker(settings.database_url)
    storage = MinioStorage(settings)
    await storage.ensure_bucket()
    redis = from_url(settings.redis_url, decode_responses=True)
    async with sessionmaker() as session:
        await import_legacy_model_key(
            session,
            SecretCipher(settings.secret_encryption_key),
            settings,
        )

    async def model_factory():
        async with sessionmaker() as session:
            runtime = await load_runtime_model(
                session,
                SecretCipher(settings.secret_encryption_key),
            )
        return FixedModelGateway(runtime)

    ctx.update(
        settings=settings,
        engine=engine,
        sessionmaker=sessionmaker,
        storage=storage,
        redis=redis,
        model_factory=model_factory,
    )


async def shutdown(ctx):
    await ctx["redis"].aclose()
    await ctx["engine"].dispose()


async def process_attachment(ctx, attachment_id: str):
    return await ingest_attachment(
        uuid.UUID(attachment_id),
        ctx["sessionmaker"],
        ctx["storage"],
        ctx["redis"],
    )


async def summarize_conversation(ctx, conversation_id: str):
    async with ctx["sessionmaker"]() as session:
        settings = await ensure_system_settings(session)
        parsed_id = uuid.UUID(conversation_id)
        memory = await get_or_create_memory(session, parsed_id)
        messages = await load_recent_messages(session, parsed_id)
        if not needs_compaction(
            messages,
            memory,
            settings.recent_token_budget or 12_000,
        ):
            await session.commit()
            return memory.revision
        gateway = await ctx["model_factory"]()
        memory = await compact_conversation(
            session,
            gateway,
            parsed_id,
            settings,
        )
        return memory.revision


class WorkerSettings:
    functions = [process_attachment, summarize_conversation]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
    max_jobs = 2
    job_timeout = 300
    keep_result = 3600
