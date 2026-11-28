import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_admin
from app.core.database import get_db
from app.models import ConversationUsage, TokenUsageEvent, User
from app.models.base import utcnow
from app.schemas.admin import ConversationUsageRead
from app.schemas.model_admin import (
    UsageBucket,
    UsageEventList,
    UsageEventRead,
    UsageSummary,
)
from app.services.admin_users import parse_cursor

router = APIRouter(
    prefix="/admin",
    tags=["admin-usage"],
    dependencies=[Depends(current_admin)],
)


def _bucket(label: object, input_tokens: object, output_tokens: object, count: object):
    return UsageBucket(
        label=str(label or "未分类"),
        input_tokens=int(input_tokens or 0),
        output_tokens=int(output_tokens or 0),
        total_tokens=int(input_tokens or 0) + int(output_tokens or 0),
        event_count=int(count or 0),
    )


@router.get("/usage/summary", response_model=UsageSummary)
async def usage_summary(
    days: int = Query(default=30, ge=1, le=365),
    session: AsyncSession = Depends(get_db),
) -> UsageSummary:
    cutoff = utcnow() - timedelta(days=days)
    base_filter = TokenUsageEvent.created_at >= cutoff
    totals = (
        await session.execute(
            select(
                func.coalesce(func.sum(TokenUsageEvent.input_tokens), 0),
                func.coalesce(func.sum(TokenUsageEvent.output_tokens), 0),
                func.count(TokenUsageEvent.id),
            ).where(base_filter)
        )
    ).one()

    day_rows = (
        await session.execute(
            select(
                func.date(TokenUsageEvent.created_at),
                func.coalesce(func.sum(TokenUsageEvent.input_tokens), 0),
                func.coalesce(func.sum(TokenUsageEvent.output_tokens), 0),
                func.count(TokenUsageEvent.id),
            )
            .where(base_filter)
            .group_by(func.date(TokenUsageEvent.created_at))
            .order_by(func.date(TokenUsageEvent.created_at))
        )
    ).all()
    user_rows = (
        await session.execute(
            select(
                User.display_name,
                func.coalesce(func.sum(TokenUsageEvent.input_tokens), 0),
                func.coalesce(func.sum(TokenUsageEvent.output_tokens), 0),
                func.count(TokenUsageEvent.id),
            )
            .join(User, User.id == TokenUsageEvent.user_id)
            .where(base_filter)
            .group_by(User.id, User.display_name)
            .order_by(
                (
                    func.sum(TokenUsageEvent.input_tokens)
                    + func.sum(TokenUsageEvent.output_tokens)
                ).desc()
            )
        )
    ).all()
    agent_rows = (
        await session.execute(
            select(
                TokenUsageEvent.agent_id,
                func.coalesce(func.sum(TokenUsageEvent.input_tokens), 0),
                func.coalesce(func.sum(TokenUsageEvent.output_tokens), 0),
                func.count(TokenUsageEvent.id),
            )
            .where(base_filter)
            .group_by(TokenUsageEvent.agent_id)
        )
    ).all()
    purpose_rows = (
        await session.execute(
            select(
                TokenUsageEvent.purpose,
                func.coalesce(func.sum(TokenUsageEvent.input_tokens), 0),
                func.coalesce(func.sum(TokenUsageEvent.output_tokens), 0),
                func.count(TokenUsageEvent.id),
            )
            .where(base_filter)
            .group_by(TokenUsageEvent.purpose)
            .order_by(
                (
                    func.sum(TokenUsageEvent.input_tokens)
                    + func.sum(TokenUsageEvent.output_tokens)
                ).desc()
            )
        )
    ).all()

    return UsageSummary(
        days=days,
        input_tokens=int(totals[0] or 0),
        output_tokens=int(totals[1] or 0),
        total_tokens=int(totals[0] or 0) + int(totals[1] or 0),
        event_count=int(totals[2] or 0),
        by_day=[_bucket(*row) for row in day_rows],
        by_user=[_bucket(*row) for row in user_rows],
        by_agent=[
            _bucket(f"琦琦" if row[0] is None else str(row[0]), *row[1:])
            for row in agent_rows
        ],
        by_purpose=[_bucket(*row) for row in purpose_rows],
    )


@router.get("/usage/events", response_model=UsageEventList)
async def usage_events(
    purpose: str | None = Query(default=None, max_length=40),
    user_id: uuid.UUID | None = None,
    conversation_id: uuid.UUID | None = None,
    cursor: str | None = None,
    limit: int = Query(default=30, ge=1, le=100),
    session: AsyncSession = Depends(get_db),
) -> UsageEventList:
    offset = parse_cursor(cursor)
    statement = select(TokenUsageEvent, User.display_name).join(
        User,
        User.id == TokenUsageEvent.user_id,
    )
    if purpose:
        statement = statement.where(TokenUsageEvent.purpose == purpose)
    if user_id:
        statement = statement.where(TokenUsageEvent.user_id == user_id)
    if conversation_id:
        statement = statement.where(
            TokenUsageEvent.conversation_id == conversation_id
        )
    statement = (
        statement.order_by(
            TokenUsageEvent.created_at.desc(),
            TokenUsageEvent.id.desc(),
        )
        .offset(offset)
        .limit(limit + 1)
    )
    rows = list((await session.execute(statement)).all())
    items = [
        UsageEventRead(
            id=event.id,
            user_id=event.user_id,
            user_name=user_name,
            conversation_id=event.conversation_id,
            agent_id=event.agent_id,
            purpose=event.purpose,
            input_tokens=event.input_tokens,
            output_tokens=event.output_tokens,
            total_tokens=event.total_tokens,
            estimated=event.estimated,
            status=event.status,
            created_at=event.created_at,
        )
        for event, user_name in rows[:limit]
    ]
    return UsageEventList(
        items=items,
        next_cursor=str(offset + limit) if len(rows) > limit else None,
    )


@router.get(
    "/conversations/{conversation_id}/usage",
    response_model=ConversationUsageRead,
)
async def admin_conversation_usage(
    conversation_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
) -> ConversationUsageRead:
    from app.models import Conversation

    conversation = await session.get(Conversation, conversation_id)
    if conversation is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="会话不存在")
    usage = await session.scalar(
        select(ConversationUsage).where(
            ConversationUsage.conversation_id == conversation_id
        )
    )
    if usage is None:
        usage = ConversationUsage(conversation_id=conversation_id)
        session.add(usage)
        await session.flush()
    return ConversationUsageRead(
        conversation_id=conversation_id,
        token_limit=conversation.token_limit,
        used_input_tokens=usage.used_input_tokens,
        used_output_tokens=usage.used_output_tokens,
        used_total_tokens=usage.used_total_tokens,
        reserved_tokens=usage.reserved_tokens,
        remaining_tokens=max(
            0,
            conversation.token_limit
            - usage.used_total_tokens
            - usage.reserved_tokens,
        ),
        revision=usage.revision,
    )
