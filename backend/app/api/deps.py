from datetime import UTC, datetime

from fastapi import Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import decode_session, session_redis_key
from app.models import User


async def current_user(
    request: Request,
    session: AsyncSession = Depends(get_db),
) -> User:
    token = request.cookies.get(request.app.state.settings.session_cookie_name)
    if not token:
        raise HTTPException(status_code=401, detail="请先登录")
    claims = decode_session(token, request.app.state.settings)
    if claims.expires_at <= datetime.now(UTC):
        raise HTTPException(status_code=401, detail="登录状态已失效")
    allowed = await request.app.state.redis.get(
        session_redis_key(claims.session_id)
    )
    if allowed != str(claims.user_id):
        raise HTTPException(status_code=401, detail="登录状态已失效")
    user = await session.get(User, claims.user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="用户不存在")
    if user.status != "active":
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
    request.state.session_id = claims.session_id
    return user
