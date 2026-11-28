import uuid

from arq.connections import RedisSettings
from redis.asyncio import from_url

from app.core.config import get_settings
from app.core.database import create_engine_and_sessionmaker
from app.core.minio_storage import MinioStorage
from app.services.documents import ingest_attachment


async def startup(ctx):
    settings = get_settings()
    engine, sessionmaker = create_engine_and_sessionmaker(settings.database_url)
    storage = MinioStorage(settings)
    await storage.ensure_bucket()
    redis = from_url(settings.redis_url, decode_responses=True)
    ctx.update(
        settings=settings,
        engine=engine,
        sessionmaker=sessionmaker,
        storage=storage,
        redis=redis,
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


class WorkerSettings:
    functions = [process_attachment]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
    max_jobs = 2
    job_timeout = 300
    keep_result = 3600
