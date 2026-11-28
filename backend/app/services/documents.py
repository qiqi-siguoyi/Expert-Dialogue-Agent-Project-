import io
import uuid
from pathlib import PurePath

import jieba
from docx import Document
from pypdf import PdfReader
from sqlalchemy import delete

from app.models import Attachment, DocumentChunk
from app.services.visuals import (
    VISUAL_DOCUMENT_CONTENT,
    render_document_pages,
)


def extract_text(data: bytes, suffix: str) -> str:
    suffix = suffix.lower()
    if suffix == ".pdf":
        reader = PdfReader(io.BytesIO(data))
        return "\n\n".join(page.extract_text() or "" for page in reader.pages)
    if suffix == ".docx":
        document = Document(io.BytesIO(data))
        return "\n".join(
            paragraph.text
            for paragraph in document.paragraphs
            if paragraph.text.strip()
        )
    if suffix in {".txt", ".md"}:
        return data.decode("utf-8-sig", errors="replace")
    raise ValueError("Unsupported document type")


def chunk_text(text: str, size: int = 800, overlap: int = 120) -> list[str]:
    normalized = " ".join(text.split())
    if not normalized:
        return []
    chunks: list[str] = []
    step = size - overlap
    for start in range(0, len(normalized), step):
        chunk = normalized[start : start + size]
        if chunk:
            chunks.append(chunk)
        if start + size >= len(normalized):
            break
    return chunks


def searchable_text(text: str) -> str:
    return " ".join(
        token.strip()
        for token in jieba.cut_for_search(text.lower())
        if token.strip()
    )


def _safe_error_message(exc: Exception) -> str:
    if isinstance(exc, ValueError) and str(exc):
        return str(exc)[:300]
    if isinstance(exc, OSError):
        return "无法读取上传文件"
    return "文档解析失败，请检查文件是否损坏"


async def ingest_attachment(
    attachment_id: uuid.UUID,
    sessionmaker,
    storage,
    redis=None,
) -> str:
    async with sessionmaker() as session:
        attachment = await session.get(Attachment, attachment_id)
        if attachment is None:
            raise ValueError("附件已不存在")
        suffix = PurePath(attachment.original_name).suffix.lower()
        try:
            data = await storage.get(attachment.object_key)
            text = extract_text(data, suffix)
            chunks = chunk_text(text)
            if not chunks and suffix in {".pdf", ".docx"}:
                visual_pages = render_document_pages(
                    data,
                    suffix,
                    max_pages=1,
                    dpi=72,
                )
                if visual_pages:
                    chunks = [VISUAL_DOCUMENT_CONTENT]
            if not chunks:
                raise ValueError("文档中没有可解析的文本")
            await session.execute(
                delete(DocumentChunk).where(
                    DocumentChunk.attachment_id == attachment_id
                )
            )
            session.add_all(
                [
                    DocumentChunk(
                        attachment_id=attachment_id,
                        ordinal=index,
                        content=chunk,
                        search_text=searchable_text(chunk),
                        char_count=len(chunk),
                    )
                    for index, chunk in enumerate(chunks)
                ]
            )
            attachment.status = "ready"
            attachment.error_message = None
            await session.commit()
        except Exception as exc:
            await session.rollback()
            attachment = await session.get(Attachment, attachment_id)
            if attachment is not None:
                attachment.status = "failed"
                attachment.error_message = _safe_error_message(exc)
                await session.commit()
            raise

        if redis is not None:
            try:
                await redis.incr(f"rag:version:{attachment.conversation_id}")
            except Exception:
                pass
        return attachment.status
