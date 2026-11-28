import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user
from app.core.database import get_db
from app.models import Attachment, Conversation, ConversationUsage, User
from app.schemas.conversation import (
    ConversationCreate,
    ConversationList,
    ConversationRead,
    ConversationUpdate,
)
from app.schemas.admin import ConversationUsageRead
from app.services.conversations import (
    decode_cursor,
    encode_cursor,
    require_conversation,
)
from app.services.system_settings import ensure_system_settings
from app.services.agent_registry import (
    ensure_default_agent,
    require_agent_access,
)

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.get("", response_model=ConversationList)
async def list_conversations(
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_db),
    query: str | None = None,
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> ConversationList:
    offset = decode_cursor(cursor)
    statement = select(Conversation).where(Conversation.user_id == user.id)
    if query and query.strip():
        statement = statement.where(
            Conversation.title.ilike(f"%{query.strip()}%")
        )
    statement = (
        statement.order_by(
            func.coalesce(
                Conversation.last_message_at,
                Conversation.created_at,
            ).desc(),
            Conversation.created_at.desc(),
        )
        .offset(offset)
        .limit(limit + 1)
    )
    rows = list((await session.scalars(statement)).all())
    has_more = len(rows) > limit
    items = rows[:limit]
    return ConversationList(
        items=[ConversationRead.model_validate(item) for item in items],
        next_cursor=encode_cursor(offset + limit) if has_more else None,
    )


@router.post(
    "",
    response_model=ConversationRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_conversation(
    payload: ConversationCreate,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_db),
) -> Conversation:
    global_settings = await ensure_system_settings(session)
    default_agent = await ensure_default_agent(session)
    agent = (
        await require_agent_access(session, user, payload.agent_id)
        if payload.agent_id is not None
        else default_agent
    )
    conversation = Conversation(
        user_id=user.id,
        title=payload.title.strip(),
        agent_id=agent.id,
        token_limit=global_settings.default_conversation_token_limit,
    )
    session.add(conversation)
    await session.flush()
    session.add(ConversationUsage(conversation_id=conversation.id))
    await session.commit()
    await session.refresh(conversation)
    return conversation


@router.get("/{conversation_id}", response_model=ConversationRead)
async def get_conversation(
    conversation_id: uuid.UUID,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_db),
) -> Conversation:
    return await require_conversation(session, conversation_id, user.id)


@router.get(
    "/{conversation_id}/usage",
    response_model=ConversationUsageRead,
)
async def get_conversation_usage(
    conversation_id: uuid.UUID,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_db),
) -> ConversationUsageRead:
    conversation = await require_conversation(
        session,
        conversation_id,
        user.id,
    )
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


@router.patch("/{conversation_id}", response_model=ConversationRead)
async def update_conversation(
    conversation_id: uuid.UUID,
    payload: ConversationUpdate,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_db),
) -> Conversation:
    conversation = await require_conversation(session, conversation_id, user.id)
    conversation.title = payload.title.strip()
    await session.commit()
    await session.refresh(conversation)
    return conversation


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: uuid.UUID,
    request: Request,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_db),
) -> Response:
    conversation = await require_conversation(session, conversation_id, user.id)
    attachments = list(
        (
            await session.scalars(
                select(Attachment).where(
                    Attachment.conversation_id == conversation.id
                )
            )
        ).all()
    )
    for attachment in attachments:
        await request.app.state.storage.delete(attachment.object_key)
    await session.delete(conversation)
    await session.commit()
    await request.app.state.redis.delete(f"rag:version:{conversation.id}")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
