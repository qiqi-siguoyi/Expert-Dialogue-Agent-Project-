import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_admin
from app.core.database import get_db
from app.models import AdminAuditLog, User
from app.schemas.admin import (
    AdminAuditList,
    AdminAuditRead,
    AdminUserList,
    AdminUserRead,
    RejectUserRequest,
    UserStatus,
)
from app.services.admin_users import (
    approve_user,
    disable_user,
    enable_user,
    list_users,
    parse_cursor,
    reject_user,
)

router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(current_admin)],
)


def _source_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("/users", response_model=AdminUserList)
async def get_users(
    status: UserStatus | None = None,
    query: str | None = Query(default=None, max_length=120),
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    session: AsyncSession = Depends(get_db),
) -> AdminUserList:
    users, next_cursor, total = await list_users(
        session,
        status=status,
        query=query,
        cursor=cursor,
        limit=limit,
    )
    return AdminUserList(
        items=[AdminUserRead.model_validate(user) for user in users],
        next_cursor=next_cursor,
        total=total,
    )


@router.post("/users/{user_id}/approve", response_model=AdminUserRead)
async def approve(
    user_id: uuid.UUID,
    request: Request,
    admin: User = Depends(current_admin),
    session: AsyncSession = Depends(get_db),
) -> User:
    return await approve_user(
        session,
        actor=admin,
        user_id=user_id,
        source_ip=_source_ip(request),
    )


@router.post("/users/{user_id}/reject", response_model=AdminUserRead)
async def reject(
    user_id: uuid.UUID,
    payload: RejectUserRequest,
    request: Request,
    admin: User = Depends(current_admin),
    session: AsyncSession = Depends(get_db),
) -> User:
    return await reject_user(
        session,
        actor=admin,
        user_id=user_id,
        reason=payload.reason,
        source_ip=_source_ip(request),
    )


@router.post("/users/{user_id}/disable", response_model=AdminUserRead)
async def disable(
    user_id: uuid.UUID,
    request: Request,
    admin: User = Depends(current_admin),
    session: AsyncSession = Depends(get_db),
) -> User:
    return await disable_user(
        session,
        actor=admin,
        user_id=user_id,
        source_ip=_source_ip(request),
    )


@router.post("/users/{user_id}/enable", response_model=AdminUserRead)
async def enable(
    user_id: uuid.UUID,
    request: Request,
    admin: User = Depends(current_admin),
    session: AsyncSession = Depends(get_db),
) -> User:
    return await enable_user(
        session,
        actor=admin,
        user_id=user_id,
        source_ip=_source_ip(request),
    )


@router.get("/audit-logs", response_model=AdminAuditList)
async def get_audit_logs(
    action: str | None = Query(default=None, max_length=80),
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    session: AsyncSession = Depends(get_db),
) -> AdminAuditList:
    offset = parse_cursor(cursor)
    statement = select(AdminAuditLog, User.display_name).outerjoin(
        User,
        User.id == AdminAuditLog.actor_id,
    )
    if action:
        statement = statement.where(AdminAuditLog.action == action)
    statement = (
        statement.order_by(
            AdminAuditLog.created_at.desc(),
            AdminAuditLog.id.desc(),
        )
        .offset(offset)
        .limit(limit + 1)
    )
    rows = list((await session.execute(statement)).all())
    next_cursor = str(offset + limit) if len(rows) > limit else None
    items = [
        AdminAuditRead(
            id=audit.id,
            actor_id=audit.actor_id,
            actor_display_name=actor_name,
            action=audit.action,
            target_type=audit.target_type,
            target_id=audit.target_id,
            change_summary=audit.change_summary,
            source_ip=audit.source_ip,
            created_at=audit.created_at,
        )
        for audit, actor_name in rows[:limit]
    ]
    return AdminAuditList(items=items, next_cursor=next_cursor)
