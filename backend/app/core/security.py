import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import HTTPException, status
from pwdlib import PasswordHash

from app.core.config import Settings

password_hasher = PasswordHash.recommended()


@dataclass(frozen=True)
class SessionClaims:
    user_id: uuid.UUID
    session_id: str
    expires_at: datetime


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return password_hasher.verify(password, password_hash)


def session_redis_key(session_id: str) -> str:
    return f"session:{session_id}"


async def issue_session(
    redis, user_id: uuid.UUID, settings: Settings
) -> tuple[str, str]:
    session_id = secrets.token_urlsafe(24)
    expires_at = datetime.now(UTC) + timedelta(seconds=settings.session_ttl_seconds)
    token = jwt.encode(
        {
            "sub": str(user_id),
            "jti": session_id,
            "iat": datetime.now(UTC),
            "exp": expires_at,
        },
        settings.session_secret,
        algorithm="HS256",
    )
    await redis.set(
        session_redis_key(session_id),
        str(user_id),
        ex=settings.session_ttl_seconds,
    )
    return token, session_id


def decode_session(token: str, settings: Settings) -> SessionClaims:
    try:
        payload = jwt.decode(token, settings.session_secret, algorithms=["HS256"])
        return SessionClaims(
            user_id=uuid.UUID(payload["sub"]),
            session_id=payload["jti"],
            expires_at=datetime.fromtimestamp(payload["exp"], UTC),
        )
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="登录状态已失效",
        ) from exc


async def revoke_session(redis, session_id: str) -> None:
    await redis.delete(session_redis_key(session_id))


async def enforce_rate_limit(
    redis,
    key: str,
    *,
    limit: int,
    window_seconds: int,
) -> None:
    async with redis.pipeline(transaction=True) as pipe:
        pipe.incr(key)
        pipe.expire(key, window_seconds, nx=True)
        count, _ = await pipe.execute()
    if int(count) > limit:
        raise HTTPException(status_code=429, detail="请求过于频繁，请稍后再试")
