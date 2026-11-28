from datetime import UTC, datetime

from fastapi import Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import decode_session, session_redis_key
from app.models import User
from app.services.auth import ensure_account_active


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
    ensure_account_active(user)
    request.state.session_id = claims.session_id
    return user


async def current_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="需要管理员权限")
    return user
