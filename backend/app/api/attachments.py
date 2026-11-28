import uuid
from pathlib import Path
from urllib.parse import quote

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Request,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user
from app.core.database import get_db
from app.models import Attachment, Conversation, User
from app.schemas.attachment import AttachmentRead
from app.services.conversations import require_conversation
from app.services.storage import validate_upload
from app.services.visuals import prepare_image

router = APIRouter(tags=["attachments"])


async def _require_attachment(
    session: AsyncSession,
    attachment_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Attachment:
    attachment = await session.scalar(
        select(Attachment)
        .join(Conversation, Attachment.conversation_id == Conversation.id)
        .where(
            Attachment.id == attachment_id,
            Conversation.user_id == user_id,
        )
    )
    if attachment is None:
        raise HTTPException(status_code=404, detail="附件不存在")
    return attachment


@router.post(
    "/conversations/{conversation_id}/attachments",
    response_model=AttachmentRead,
    status_code=status.HTTP_201_CREATED,
)
async def upload_attachment(
    conversation_id: uuid.UUID,
    request: Request,
    file: UploadFile = File(...),
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_db),
) -> Attachment:
    conversation = await require_conversation(session, conversation_id, user.id)
    settings = request.app.state.settings
    max_bytes = settings.max_upload_mb * 1024 * 1024
    data = await file.read(max_bytes + 1)
    kind, suffix = validate_upload(
        file.filename,
        file.content_type,
        len(data),
        settings.max_upload_mb,
    )
    if kind == "image":
        try:
            prepare_image(data, max_dimension=1, jpeg_quality=1)
        except ValueError as exc:
            raise HTTPException(status_code=415, detail="图片文件无法读取") from exc
    original_name = Path(file.filename or "").name
    object_key = f"conversations/{conversation.id}/{uuid.uuid4()}{suffix}"
    content_type = file.content_type or "application/octet-stream"

    try:
        await request.app.state.storage.put(object_key, data, content_type)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="文件存储暂时不可用") from exc

    attachment = Attachment(
        conversation_id=conversation.id,
        user_id=user.id,
        original_name=original_name,
        content_type=content_type,
        size_bytes=len(data),
        object_key=object_key,
        kind=kind,
        status="processing" if kind == "document" else "ready",
    )
    session.add(attachment)
    await session.commit()
    await session.refresh(attachment)

    if kind == "document":
        try:
            await request.app.state.document_queue.enqueue(attachment.id)
        except Exception as exc:
            attachment.status = "failed"
            attachment.error_message = "文档处理队列暂时不可用"
            await session.commit()
            raise HTTPException(
                status_code=503,
                detail="文档处理队列暂时不可用",
            ) from exc
    return attachment


@router.get(
    "/conversations/{conversation_id}/attachments",
    response_model=list[AttachmentRead],
)
async def list_attachments(
    conversation_id: uuid.UUID,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_db),
) -> list[Attachment]:
    await require_conversation(session, conversation_id, user.id)
    statement = (
        select(Attachment)
        .where(Attachment.conversation_id == conversation_id)
        .order_by(Attachment.created_at.desc())
    )
    return list((await session.scalars(statement)).all())


@router.get("/attachments/{attachment_id}/content")
async def download_attachment(
    attachment_id: uuid.UUID,
    request: Request,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_db),
) -> Response:
    attachment = await _require_attachment(session, attachment_id, user.id)
    try:
        data = await request.app.state.storage.get(attachment.object_key)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="文件存储暂时不可用") from exc
    disposition = "inline" if attachment.kind == "image" else "attachment"
    encoded_name = quote(attachment.original_name, safe="")
    return Response(
        content=data,
        media_type=attachment.content_type,
        headers={
            "Content-Disposition": (
                f"{disposition}; filename*=UTF-8''{encoded_name}"
            ),
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete(
    "/attachments/{attachment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_attachment(
    attachment_id: uuid.UUID,
    request: Request,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_db),
) -> Response:
    attachment = await _require_attachment(session, attachment_id, user.id)
    object_key = attachment.object_key
    conversation_id = attachment.conversation_id
    await session.delete(attachment)
    await session.commit()
    await request.app.state.storage.delete(object_key)
    await request.app.state.redis.incr(f"rag:version:{conversation_id}")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
