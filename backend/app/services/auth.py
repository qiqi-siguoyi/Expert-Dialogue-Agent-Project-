from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, verify_password
from app.models import User


async def register_user(
    session: AsyncSession,
    *,
    email: str,
    display_name: str,
    password: str,
) -> User:
    normalized_email = email.strip().lower()
    existing = await session.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise HTTPException(status_code=409, detail="该邮箱已注册")

    user = User(
        email=normalized_email,
        display_name=display_name.strip(),
        password_hash=hash_password(password),
        status="pending",
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail="该邮箱已注册") from exc
    await session.refresh(user)
    return user


async def authenticate_user(
    session: AsyncSession,
    *,
    email: str,
    password: str,
) -> User:
    user = await session.scalar(
        select(User).where(User.email == email.strip().lower())
    )
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=401, detail="邮箱或密码错误")
    return user


def ensure_account_active(user: User) -> None:
    if user.status == "active":
        return
    code = {
        "pending": "registration_pending",
        "rejected": "registration_rejected",
        "disabled": "account_disabled",
    }.get(user.status, "account_unavailable")
    raise HTTPException(
        status_code=403,
        detail={
            "code": code,
            "status": user.status,
            "reason": user.status_reason,
        },
    )


async def reapply_user(
    session: AsyncSession,
    *,
    email: str,
    current_password: str,
    display_name: str,
    new_password: str | None,
) -> User:
    user = await authenticate_user(
        session,
        email=email,
        password=current_password,
    )
    if user.status != "rejected":
        raise HTTPException(status_code=409, detail="当前账号无需重新提交")
    user.display_name = display_name.strip()
    if new_password:
        user.password_hash = hash_password(new_password)
    user.status = "pending"
    user.status_reason = None
    await session.commit()
    await session.refresh(user)
    return user
