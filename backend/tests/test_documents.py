import io

import pytest
from docx import Document
from sqlalchemy import select

from app.models import Attachment, Conversation, DocumentChunk, User
from app.services.documents import chunk_text, ingest_attachment


def test_chunk_text_uses_overlap():
    chunks = chunk_text("a" * 900, size=800, overlap=120)
    assert [len(chunk) for chunk in chunks] == [800, 220]
    assert chunks[0][-120:] == chunks[1][:120]


@pytest.mark.asyncio
async def test_worker_indexes_docx(
    isolated_sessionmaker,
    fake_storage,
):
    docx_buffer = io.BytesIO()
    document = Document()
    document.add_paragraph("项目代号是北极星。")
    document.save(docx_buffer)
    data = docx_buffer.getvalue()

    async with isolated_sessionmaker() as session:
        user = User(
            email="worker@example.com",
            display_name="Worker",
            password_hash="hash",
        )
        conversation = Conversation(user=user)
        attachment = Attachment(
            conversation=conversation,
            user=user,
            original_name="brief.docx",
            content_type=(
                "application/vnd.openxmlformats-officedocument."
                "wordprocessingml.document"
            ),
            size_bytes=len(data),
            object_key="conversations/test/brief.docx",
            kind="document",
            status="processing",
        )
        session.add(attachment)
        await session.commit()
        attachment_id = attachment.id
        await fake_storage.put(
            attachment.object_key,
            data,
            attachment.content_type,
        )

    status = await ingest_attachment(
        attachment_id,
        isolated_sessionmaker,
        fake_storage,
    )
    assert status == "ready"

    async with isolated_sessionmaker() as session:
        attachment = await session.get(Attachment, attachment_id)
        chunks = list(
            (
                await session.scalars(
                    select(DocumentChunk).where(
                        DocumentChunk.attachment_id == attachment_id
                    )
                )
            ).all()
        )
        assert attachment.status == "ready"
        assert len(chunks) == 1
        assert "北极星" in chunks[0].content
