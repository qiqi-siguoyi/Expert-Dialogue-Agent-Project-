import asyncio
import secrets
import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy import case, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user
from app.core.database import get_db
from app.models import Conversation, Message, SystemSettings, User
from app.schemas.message import ChatRequest, MessageList, MessageRead
from app.services.chat import (
    BASE_SYSTEM_PROMPT,
    encode_sse,
    title_from_message,
    utcnow_naive,
)
from app.services.conversations import require_conversation
from app.services.model import (
    ModelAuthFailed,
    ModelNotConfigured,
    ModelRequestError,
    ModelUnavailable,
)
from app.services.model_gateway import FIXED_MODEL_NAME
from app.services.model_gateway import get_context_token_limit
from app.services.memory import (
    build_agent_messages,
    compact_conversation,
    estimate_messages_tokens,
    get_or_create_memory,
    load_recent_messages,
    needs_compaction,
)
from app.services.retrieval import (
    Citation,
    citation_to_dict,
    retrieve_chunks,
)
from app.services.visuals import load_image_context
from app.services.system_settings import ensure_system_settings
from app.services.token_quota import QuotaExceeded, reserve_tokens, settle_tokens

router = APIRouter(prefix="/conversations", tags=["messages"])


async def _prepare_agent_context(
    request: Request,
    session: AsyncSession,
    *,
    conversation: Conversation,
    user_message: Message,
    system_prompt: str,
    current_user_parts: list[dict[str, object]],
) -> tuple[list[dict[str, object]], SystemSettings, str | None]:
    global_settings = await ensure_system_settings(session)
    memory = await get_or_create_memory(session, conversation.id)
    recent = await load_recent_messages(session, conversation.id)
    memory_status: str | None = None
    recent_budget = global_settings.recent_token_budget or 12_000

    if needs_compaction(recent, memory, recent_budget):
        lock_key = f"conversation-memory-lock:{conversation.id}"
        acquired = await request.app.state.redis.set(
            lock_key,
            "1",
            nx=True,
            ex=60,
        )
        if acquired:
            try:
                gateway = await request.app.state.model_factory()
                memory = await compact_conversation(
                    session,
                    gateway,
                    conversation.id,
                    global_settings,
                )
                memory_status = "compacted"
            except Exception:
                memory_status = "summary_unavailable"
                await session.rollback()
                memory = await get_or_create_memory(session, conversation.id)
            finally:
                await request.app.state.redis.delete(lock_key)
        else:
            memory_status = "summary_in_progress"

    recent = await load_recent_messages(session, conversation.id)
    recent_payload = [
        {"role": message.role, "content": message.content}
        for message in recent
        if message.id != user_message.id
    ]
    current_content: str | list[dict[str, object]] = user_message.content
    if current_user_parts:
        current_content = [
            {"type": "text", "text": user_message.content},
            *current_user_parts,
        ]
    max_context = await get_context_token_limit(session)
    messages = build_agent_messages(
        summary=memory.summary,
        recent_messages=recent_payload,
        current_message={"role": "user", "content": current_content},
        system_prompt=system_prompt,
        max_context_tokens=max_context,
    )
    return messages, global_settings, memory_status


def _stream_response(
    request,
    *,
    conversation_id: uuid.UUID,
    user_message: Message,
    assistant_message: Message,
    model_messages: list[dict[str, object]],
    citations: list[Citation],
    user_id: uuid.UUID,
    purpose: str,
    estimated_prompt_tokens: int,
    max_output_tokens: int,
    memory_status: str | None,
) -> StreamingResponse:
    stream_id = secrets.token_urlsafe(18)
    settings = request.app.state.settings
    cancel_key = f"chat:cancel:{stream_id}"

    async def event_stream() -> AsyncIterator[str]:
        content_parts: list[str] = []
        usage: dict[str, int] | None = None
        reserved_tokens = 0
        final_status = "completed"
        error_code: str | None = None

        yield encode_sse(
            "meta",
            {
                "stream_id": stream_id,
                "user_message_id": str(user_message.id),
                "assistant_message_id": str(assistant_message.id),
                "model": FIXED_MODEL_NAME,
                "citations": [
                    citation_to_dict(citation) for citation in citations
                ],
                **({"memory_status": memory_status} if memory_status else {}),
            },
        )

        try:
            try:
                async with request.app.state.sessionmaker() as quota_session:
                    reserved_tokens = await reserve_tokens(
                        quota_session,
                        conversation_id=conversation_id,
                        estimated_tokens=(
                            estimated_prompt_tokens + max_output_tokens
                        ),
                    )
            except QuotaExceeded as exc:
                final_status = "failed"
                error_code = exc.code
                yield encode_sse(
                    "error",
                    {
                        "code": exc.code,
                        "message": "本会话的 Token 额度已用尽，请联系管理员调整额度。",
                        "retryable": False,
                    },
                )
                return

            gateway = await request.app.state.model_factory()
            async for chunk in gateway.stream(
                model_messages,
                max_tokens=max_output_tokens,
            ):
                if await request.app.state.redis.get(cancel_key):
                    final_status = "stopped"
                    break
                if chunk.content:
                    content_parts.append(chunk.content)
                    yield encode_sse("delta", {"content": chunk.content})
                if chunk.usage is not None:
                    usage = chunk.usage
        except asyncio.CancelledError:
            final_status = "stopped"
            raise
        except ModelNotConfigured:
            final_status = "failed"
            error_code = "model_not_configured"
            yield encode_sse(
                "error",
                {
                    "code": error_code,
                    "message": "尚未配置模型凭据，请管理员在后台设置后重试。",
                    "retryable": False,
                },
            )
        except ModelAuthFailed:
            final_status = "failed"
            error_code = "model_auth_failed"
            yield encode_sse(
                "error",
                {
                    "code": error_code,
                    "message": "模型服务认证失败，请管理员检查 API Key。",
                    "retryable": False,
                },
            )
        except ModelUnavailable:
            final_status = "failed"
            error_code = "model_unavailable"
            yield encode_sse(
                "error",
                {
                    "code": error_code,
                    "message": "模型服务暂时不可用，请稍后重试。",
                    "retryable": True,
                },
            )
        except ModelRequestError:
            final_status = "failed"
            error_code = "model_unavailable"
            yield encode_sse(
                "error",
                {
                    "code": error_code,
                    "message": "模型服务暂时不可用，请稍后重试。",
                    "retryable": True,
                },
            )
        except Exception:
            final_status = "failed"
            error_code = "internal_error"
            yield encode_sse(
                "error",
                {
                    "code": error_code,
                    "message": "生成回复时发生错误，请稍后重试。",
                    "retryable": True,
                },
            )
        finally:
            content = "".join(content_parts)
            estimated = bool(reserved_tokens) and usage is None
            input_tokens = (
                int(usage.get("prompt_tokens", 0))
                if usage is not None
                else (estimated_prompt_tokens if reserved_tokens else 0)
            )
            output_tokens = (
                int(usage.get("completion_tokens", 0))
                if usage is not None
                else (max_output_tokens if reserved_tokens else 0)
            )
            async with request.app.state.sessionmaker() as session:
                stored_message = await session.get(Message, assistant_message.id)
                stored_conversation = await session.get(
                    Conversation, conversation_id
                )
                if stored_message is not None:
                    stored_message.content = content
                    stored_message.status = final_status
                    stored_message.model = FIXED_MODEL_NAME
                    stored_message.error_code = error_code
                    usage_payload: dict[str, object] = dict(usage or {})
                    usage_payload.update(
                        {
                            "prompt_tokens": input_tokens,
                            "completion_tokens": output_tokens,
                            "total_tokens": input_tokens + output_tokens,
                            "estimated": estimated,
                            "citations": [
                                citation_to_dict(citation)
                                for citation in citations
                            ],
                        }
                    )
                    stored_message.usage = usage_payload
                if stored_conversation is not None:
                    stored_conversation.last_message_at = utcnow_naive()
                await session.commit()
            if reserved_tokens:
                async with request.app.state.sessionmaker() as quota_session:
                    await settle_tokens(
                        quota_session,
                        conversation_id=conversation_id,
                        user_id=user_id,
                        message_id=assistant_message.id,
                        purpose=purpose,
                        input_tokens=input_tokens,
                        output_tokens=output_tokens,
                        reserved_tokens=reserved_tokens,
                        estimated=estimated,
                        status=final_status,
                    )
            if final_status == "completed":
                try:
                    await request.app.state.document_queue.enqueue_memory(
                        conversation_id
                    )
                except Exception:
                    pass
            await request.app.state.redis.delete(cancel_key)

        if final_status != "failed":
            yield encode_sse(
                "done",
                {
                    "message_id": str(assistant_message.id),
                    "status": final_status,
                    "usage": {
                        "prompt_tokens": input_tokens,
                        "completion_tokens": output_tokens,
                        "total_tokens": input_tokens + output_tokens,
                    },
                },
            )

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/{conversation_id}/messages", response_model=MessageList)
async def list_messages(
    conversation_id: uuid.UUID,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_db),
) -> MessageList:
    await require_conversation(session, conversation_id, user.id)
    statement = (
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(
            Message.created_at.asc(),
            case((Message.role == "user", 0), else_=1),
            Message.id.asc(),
        )
    )
    items = list((await session.scalars(statement)).all())
    return MessageList(
        items=[MessageRead.model_validate(item) for item in items]
    )


@router.post("/{conversation_id}/messages/stream")
async def stream_message(
    conversation_id: uuid.UUID,
    payload: ChatRequest,
    request: Request,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    conversation = await require_conversation(session, conversation_id, user.id)
    content = payload.content.strip()
    if not content:
        raise HTTPException(status_code=422, detail="消息不能为空")

    user_message = Message(
        conversation_id=conversation.id,
        role="user",
        content=content,
        status="completed",
    )
    session.add(user_message)
    if conversation.title == "新对话":
        conversation.title = title_from_message(content)
    await session.commit()
    await session.refresh(user_message)

    retrieval = await retrieve_chunks(
        session,
        request.app.state.redis,
        conversation.id,
        content,
    )
    visual = await load_image_context(
        session,
        request.app.state.storage,
        conversation.id,
        first_index=len(retrieval.citations) + 1,
        max_images=(
            request.app.state.settings.vision_max_images_per_message
            if request.app.state.settings.multimodal_enabled
            else 0
        ),
        detail=request.app.state.settings.vision_detail,
        max_dimension=request.app.state.settings.vision_max_dimension,
        jpeg_quality=request.app.state.settings.vision_jpeg_quality,
        max_document_pages=request.app.state.settings.vision_pdf_max_pages,
        document_dpi=request.app.state.settings.vision_pdf_dpi,
    )
    system_prompt = "\n\n".join(
        block
        for block in (
            retrieval.prompt_block,
            visual.prompt_block,
            BASE_SYSTEM_PROMPT,
        )
        if block
    )
    model_messages, global_settings, memory_status = (
        await _prepare_agent_context(
            request,
            session,
            conversation=conversation,
            user_message=user_message,
            system_prompt=system_prompt,
            current_user_parts=visual.user_parts,
        )
    )
    assistant_message = Message(
        conversation_id=conversation.id,
        role="assistant",
        content="",
        status="pending",
        model=FIXED_MODEL_NAME,
    )
    session.add(assistant_message)
    await session.commit()
    await session.refresh(assistant_message)

    return _stream_response(
        request,
        conversation_id=conversation.id,
        user_message=user_message,
        assistant_message=assistant_message,
        model_messages=model_messages,
        citations=[*retrieval.citations, *visual.citations],
        user_id=user.id,
        purpose="chat",
        estimated_prompt_tokens=estimate_messages_tokens(model_messages),
        max_output_tokens=global_settings.output_token_reserve or 4_000,
        memory_status=memory_status,
    )


@router.post("/{conversation_id}/messages/{message_id}/regenerate/stream")
async def regenerate_message(
    conversation_id: uuid.UUID,
    message_id: uuid.UUID,
    request: Request,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    await require_conversation(session, conversation_id, user.id)
    target = await session.scalar(
        select(Message).where(
            Message.id == message_id,
            Message.conversation_id == conversation_id,
        )
    )
    if target is None:
        raise HTTPException(status_code=404, detail="消息不存在")

    user_message = target
    if target.role == "assistant":
        user_message = await session.scalar(
            select(Message)
            .where(
                Message.conversation_id == conversation_id,
                Message.role == "user",
                Message.created_at <= target.created_at,
            )
            .order_by(Message.created_at.desc())
            .limit(1)
        )
    if user_message is None:
        raise HTTPException(status_code=404, detail="找不到可重新生成的用户消息")

    retrieval = await retrieve_chunks(
        session,
        request.app.state.redis,
        conversation_id,
        user_message.content,
    )
    visual = await load_image_context(
        session,
        request.app.state.storage,
        conversation_id,
        first_index=len(retrieval.citations) + 1,
        max_images=(
            request.app.state.settings.vision_max_images_per_message
            if request.app.state.settings.multimodal_enabled
            else 0
        ),
        detail=request.app.state.settings.vision_detail,
        max_dimension=request.app.state.settings.vision_max_dimension,
        jpeg_quality=request.app.state.settings.vision_jpeg_quality,
        max_document_pages=request.app.state.settings.vision_pdf_max_pages,
        document_dpi=request.app.state.settings.vision_pdf_dpi,
    )
    system_prompt = "\n\n".join(
        block
        for block in (
            retrieval.prompt_block,
            visual.prompt_block,
            BASE_SYSTEM_PROMPT,
        )
        if block
    )
    conversation = await require_conversation(session, conversation_id, user.id)
    model_messages, global_settings, memory_status = (
        await _prepare_agent_context(
            request,
            session,
            conversation=conversation,
            user_message=user_message,
            system_prompt=system_prompt,
            current_user_parts=visual.user_parts,
        )
    )
    assistant_message = Message(
        conversation_id=conversation_id,
        role="assistant",
        content="",
        status="pending",
        model=FIXED_MODEL_NAME,
    )
    session.add(assistant_message)
    await session.commit()
    await session.refresh(assistant_message)
    return _stream_response(
        request,
        conversation_id=conversation_id,
        user_message=user_message,
        assistant_message=assistant_message,
        model_messages=model_messages,
        citations=[*retrieval.citations, *visual.citations],
        user_id=user.id,
        purpose="regenerate",
        estimated_prompt_tokens=estimate_messages_tokens(model_messages),
        max_output_tokens=global_settings.output_token_reserve or 4_000,
        memory_status=memory_status,
    )


@router.post(
    "/{conversation_id}/streams/{stream_id}/cancel",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def cancel_stream(
    conversation_id: uuid.UUID,
    stream_id: str,
    request: Request,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_db),
) -> Response:
    await require_conversation(session, conversation_id, user.id)
    await request.app.state.redis.set(
        f"chat:cancel:{stream_id}",
        "1",
        ex=60,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
