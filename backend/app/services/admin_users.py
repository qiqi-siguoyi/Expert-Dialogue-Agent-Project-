import uuid
from typing import Any

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AdminAuditLog, User
from app.models.base import utcnow


def record_admin_action(
    session: AsyncSession,
    *,
    actor: User,
    action: str,
    target_type: str,
    target_id: uuid.UUID,
    change_summary: dict[str, Any],
    source_ip: str | None,
) -> None:
    session.add(
        AdminAuditLog(
            actor_id=actor.id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            change_summary=change_summary,
            source_ip=source_ip,
        )
    )


def parse_cursor(cursor: str | None) -> int:
    if cursor is None:
        return 0
    try:
        offset = int(cursor)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="无效的分页游标") from exc
    if offset < 0:
        raise HTTPException(status_code=400, detail="无效的分页游标")
    return offset


async def list_users(
    session: AsyncSession,
    *,
    status: str | None,
    query: str | None,
    cursor: str | None,
    limit: int,
) -> tuple[list[User], str | None, int]:
    offset = parse_cursor(cursor)
    filters = []
    if status:
        filters.append(User.status == status)
    if query and query.strip():
        pattern = f"%{query.strip()}%"
        filters.append(
            or_(
                User.email.ilike(pattern),
                User.display_name.ilike(pattern),
            )
        )
    statement = select(User)
    count_statement = select(func.count()).select_from(User)
    if filters:
        statement = statement.where(*filters)
        count_statement = count_statement.where(*filters)
    statement = (
        statement.order_by(User.created_at.desc(), User.id.desc())
        .offset(offset)
        .limit(limit + 1)
    )
    users = list((await session.scalars(statement)).all())
    total = int(await session.scalar(count_statement) or 0)
    next_cursor = str(offset + limit) if len(users) > limit else None
    return users[:limit], next_cursor, total


async def _target_user(
    session: AsyncSession,
    user_id: uuid.UUID,
) -> User:
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    return user


def _require_transition(user: User, expected: str, next_status: str) -> None:
    if user.status != expected:
        raise HTTPException(
            status_code=409,
            detail=f"无法从 {user.status} 状态切换到 {next_status}",
        )


async def approve_user(
    session: AsyncSession,
    *,
    actor: User,
    user_id: uuid.UUID,
    source_ip: str | None,
) -> User:
    user = await _target_user(session, user_id)
    _require_transition(user, "pending", "active")
    previous = user.status
    user.status = "active"
    user.status_reason = None
    user.reviewed_by_id = actor.id
    user.reviewed_at = utcnow()
    record_admin_action(
        session,
        actor=actor,
        action="user_approved",
        target_type="user",
        target_id=user.id,
        change_summary={"status": {"from": previous, "to": "active"}},
        source_ip=source_ip,
    )
    await session.commit()
    await session.refresh(user)
    return user


async def reject_user(
    session: AsyncSession,
    *,
    actor: User,
    user_id: uuid.UUID,
    reason: str,
    source_ip: str | None,
) -> User:
    user = await _target_user(session, user_id)
    _require_transition(user, "pending", "rejected")
    previous = user.status
    normalized_reason = reason.strip()
    if not normalized_reason:
        raise HTTPException(status_code=422, detail="请填写拒绝原因")
    user.status = "rejected"
    user.status_reason = normalized_reason
    user.reviewed_by_id = actor.id
    user.reviewed_at = utcnow()
    record_admin_action(
        session,
        actor=actor,
        action="user_rejected",
        target_type="user",
        target_id=user.id,
        change_summary={
            "status": {"from": previous, "to": "rejected"},
            "reason": normalized_reason,
        },
        source_ip=source_ip,
    )
    await session.commit()
    await session.refresh(user)
    return user


async def disable_user(
    session: AsyncSession,
    *,
    actor: User,
    user_id: uuid.UUID,
    source_ip: str | None,
) -> User:
    user = await _target_user(session, user_id)
    _require_transition(user, "active", "disabled")
    if user.id == actor.id:
        raise HTTPException(status_code=409, detail="不能停用当前登录管理员")
    if user.role == "admin":
        active_admins = await session.scalar(
            select(func.count())
            .select_from(User)
            .where(User.role == "admin", User.status == "active")
        )
        if int(active_admins or 0) <= 1:
            raise HTTPException(status_code=409, detail="不能停用最后一个管理员")
    user.status = "disabled"
    user.status_reason = "管理员停用"
    user.reviewed_by_id = actor.id
    user.reviewed_at = utcnow()
    record_admin_action(
        session,
        actor=actor,
        action="user_disabled",
        target_type="user",
        target_id=user.id,
        change_summary={"status": {"from": "active", "to": "disabled"}},
        source_ip=source_ip,
    )
    await session.commit()
    await session.refresh(user)
    return user


async def enable_user(
    session: AsyncSession,
    *,
    actor: User,
    user_id: uuid.UUID,
    source_ip: str | None,
) -> User:
    user = await _target_user(session, user_id)
    _require_transition(user, "disabled", "active")
    user.status = "active"
    user.status_reason = None
    user.reviewed_by_id = actor.id
    user.reviewed_at = utcnow()
    record_admin_action(
        session,
        actor=actor,
        action="user_enabled",
        target_type="user",
        target_id=user.id,
        change_summary={"status": {"from": "disabled", "to": "active"}},
        source_ip=source_ip,
    )
    await session.commit()
    await session.refresh(user)
    return user
