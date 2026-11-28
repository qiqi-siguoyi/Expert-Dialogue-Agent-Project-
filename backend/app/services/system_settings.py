from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import SystemSettings


async def ensure_system_settings(session: AsyncSession) -> SystemSettings:
    settings = await session.scalar(
        select(SystemSettings).where(SystemSettings.singleton_key == "global")
    )
    if settings is None:
        settings = SystemSettings(singleton_key="global")
        session.add(settings)
        await session.flush()
    return settings
