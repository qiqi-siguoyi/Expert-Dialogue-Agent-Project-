import pytest
from sqlalchemy import func, select

from app.models import (
    Conversation,
    ConversationUsage,
    TokenUsageEvent,
    User,
)
from app.services.token_quota import (
    QuotaExceeded,
    reserve_tokens,
    settle_tokens,
)


@pytest.mark.asyncio
async def test_reservation_prevents_over_budget(isolated_sessionmaker):
    async with isolated_sessionmaker() as session:
        user = User(
            email="q@example.com",
            display_name="Q",
            password_hash="x",
        )
        conversation = Conversation(
            user=user,
            title="Q",
            token_limit=100,
        )
        session.add(conversation)
        await session.commit()
        await session.refresh(conversation)
        session.add(ConversationUsage(conversation_id=conversation.id))
        await session.commit()

    async with isolated_sessionmaker() as session:
        reserved = await reserve_tokens(
            session,
            conversation_id=conversation.id,
            estimated_tokens=70,
        )
    assert reserved == 70

    with pytest.raises(QuotaExceeded) as error:
        async with isolated_sessionmaker() as session:
            await reserve_tokens(
                session,
                conversation_id=conversation.id,
                estimated_tokens=40,
            )
    assert getattr(error.value, "code", "") == "conversation_quota_exhausted"


@pytest.mark.asyncio
async def test_settlement_reconciles_usage_and_writes_event(
    isolated_sessionmaker,
):
    async with isolated_sessionmaker() as session:
        user = User(
            email="settle@example.com",
            display_name="Settle",
            password_hash="x",
        )
        conversation = Conversation(
            user=user,
            title="Settle",
            token_limit=1_000,
        )
        session.add(conversation)
        await session.commit()
        await session.refresh(conversation)
        user_id = user.id
        conversation_id = conversation.id

    async with isolated_sessionmaker() as session:
        reserved = await reserve_tokens(
            session,
            conversation_id=conversation_id,
            estimated_tokens=120,
        )
        await settle_tokens(
            session,
            conversation_id=conversation_id,
            user_id=user_id,
            message_id=None,
            purpose="chat",
            input_tokens=80,
            output_tokens=20,
            reserved_tokens=reserved,
            estimated=False,
            status="completed",
        )
        usage = await session.scalar(
            select(ConversationUsage).where(
                ConversationUsage.conversation_id == conversation_id
            )
        )
        event_count = await session.scalar(
            select(func.count()).select_from(TokenUsageEvent)
        )

    assert usage is not None
    assert usage.used_input_tokens == 80
    assert usage.used_output_tokens == 20
    assert usage.used_total_tokens == 100
    assert usage.reserved_tokens == 0
    assert usage.revision == 1
    assert event_count == 1
