from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.security import hash_password
from app.models import User


async def ensure_bootstrap_admin(
    session: AsyncSession,
    settings: Settings,
) -> User | None:
    email = settings.bootstrap_admin_email.strip().lower()
    if not email:
        return None
    if not settings.bootstrap_admin_password:
        raise RuntimeError(
            "BOOTSTRAP_ADMIN_PASSWORD is required when "
            "BOOTSTRAP_ADMIN_EMAIL is configured"
        )

    admin_exists = await session.scalar(
        select(User.id).where(User.role == "admin").limit(1)
    )
    if admin_exists is not None:
        return None

    existing = await session.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise RuntimeError(
            "BOOTSTRAP_ADMIN_EMAIL belongs to a non-admin user; "
            "refusing to elevate it"
        )

    display_name = settings.bootstrap_admin_display_name.strip()
    if not display_name:
        raise RuntimeError("BOOTSTRAP_ADMIN_DISPLAY_NAME cannot be empty")

    user = User(
        email=email,
        display_name=display_name,
        password_hash=hash_password(settings.bootstrap_admin_password),
        role="admin",
        status="active",
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user
