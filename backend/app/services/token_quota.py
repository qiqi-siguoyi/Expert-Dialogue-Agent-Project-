import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Conversation, ConversationUsage, TokenUsageEvent
from app.services.model_gateway import FIXED_MODEL_NAME


class QuotaExceeded(RuntimeError):
    code = "conversation_quota_exhausted"

    def __init__(self, *, used: int, reserved: int, limit: int) -> None:
        self.used = used
        self.reserved = reserved
        self.limit = limit
        super().__init__("会话 Token 额度已用尽")


async def _locked_conversation(
    session: AsyncSession,
    conversation_id: uuid.UUID,
) -> Conversation:
    conversation = await session.scalar(
        select(Conversation)
        .where(Conversation.id == conversation_id)
        .with_for_update()
    )
    if conversation is None:
        raise LookupError("conversation not found")
    return conversation


async def _locked_usage(
    session: AsyncSession,
    conversation_id: uuid.UUID,
) -> ConversationUsage:
    usage = await session.scalar(
        select(ConversationUsage)
        .where(ConversationUsage.conversation_id == conversation_id)
        .with_for_update()
    )
    if usage is None:
        usage = ConversationUsage(conversation_id=conversation_id)
        session.add(usage)
        await session.flush()
    return usage


async def reserve_tokens(
    session: AsyncSession,
    *,
    conversation_id: uuid.UUID,
    estimated_tokens: int,
) -> int:
    if estimated_tokens <= 0:
        raise ValueError("estimated_tokens must be positive")
    conversation = await _locked_conversation(session, conversation_id)
    usage = await _locked_usage(session, conversation_id)
    projected = usage.used_total_tokens + usage.reserved_tokens + estimated_tokens
    if projected > conversation.token_limit:
        raise QuotaExceeded(
            used=usage.used_total_tokens,
            reserved=usage.reserved_tokens,
            limit=conversation.token_limit,
        )
    usage.reserved_tokens += estimated_tokens
    await session.commit()
    return estimated_tokens


async def settle_tokens(
    session: AsyncSession,
    *,
    conversation_id: uuid.UUID,
    user_id: uuid.UUID,
    message_id: uuid.UUID | None,
    purpose: str,
    input_tokens: int,
    output_tokens: int,
    reserved_tokens: int,
    estimated: bool,
    status: str,
) -> None:
    input_tokens = max(0, input_tokens)
    output_tokens = max(0, output_tokens)
    reserved_tokens = max(0, reserved_tokens)
    await _locked_conversation(session, conversation_id)
    usage = await _locked_usage(session, conversation_id)
    usage.reserved_tokens = max(0, usage.reserved_tokens - reserved_tokens)
    usage.used_input_tokens += input_tokens
    usage.used_output_tokens += output_tokens
    usage.used_total_tokens += input_tokens + output_tokens
    usage.revision += 1
    session.add(
        TokenUsageEvent(
            user_id=user_id,
            conversation_id=conversation_id,
            message_id=message_id,
            purpose=purpose,
            model=FIXED_MODEL_NAME,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=input_tokens + output_tokens,
            reserved_tokens=reserved_tokens,
            estimated=estimated,
            status=status,
        )
    )
    await session.commit()


@dataclass
class TokenQuota:
    session: AsyncSession
    conversation_id: uuid.UUID
    user_id: uuid.UUID

    async def reserve(self, *, estimated_tokens: int) -> int:
        return await reserve_tokens(
            self.session,
            conversation_id=self.conversation_id,
            estimated_tokens=estimated_tokens,
        )

    async def settle(
        self,
        *,
        input_tokens: int,
        output_tokens: int,
        reserved_tokens: int,
        purpose: str,
        estimated: bool,
        status: str,
        message_id: uuid.UUID | None = None,
    ) -> None:
        await settle_tokens(
            self.session,
            conversation_id=self.conversation_id,
            user_id=self.user_id,
            message_id=message_id,
            purpose=purpose,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            reserved_tokens=reserved_tokens,
            estimated=estimated,
            status=status,
        )
