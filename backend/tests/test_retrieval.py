import base64
import io
from uuid import UUID

import pytest
from docx import Document
from docx.shared import Inches
from httpx import AsyncClient
from PIL import Image
from reportlab.pdfgen import canvas

from app.models import Attachment, DocumentChunk
from app.services.documents import ingest_attachment, searchable_text
from app.services.retrieval import bm25_rank


PNG_PIXEL = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
    "+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


def test_bm25_prefers_exact_document_term():
    documents = [
        "北极星项目的负责人是林然。",
        "这是一段与天气有关的普通文本。",
    ]
    ranked = bm25_rank("北极星项目负责人", documents, top_k=1)
    assert ranked[0][0] == 0
    assert ranked[0][1] > 0


@pytest.mark.asyncio
async def test_chat_meta_contains_document_citation(
    rag_app,
    rag_client: AsyncClient,
):
    await rag_client.post(
        "/api/auth/register",
        json={
            "email": "rag@example.com",
            "display_name": "RAG",
            "password": "correct-horse-battery",
        },
    )
    conversation_id = (
        await rag_client.post("/api/conversations", json={})
    ).json()["id"]
    uploaded = (
        await rag_client.post(
            f"/api/conversations/{conversation_id}/attachments",
            files={
                "file": (
                    "project.md",
                    "项目代号是北极星，负责人是林然。".encode(),
                    "text/markdown",
                )
            },
        )
    ).json()

    async with rag_app.state.sessionmaker() as session:
        attachment = await session.get(Attachment, UUID(uploaded["id"]))
        attachment.status = "ready"
        session.add(
            DocumentChunk(
                attachment_id=attachment.id,
                ordinal=0,
                content="项目代号是北极星，负责人是林然。",
                search_text="北极星 项目 负责人 林然",
                char_count=17,
            )
        )
        await session.commit()

    response = await rag_client.post(
        f"/api/conversations/{conversation_id}/messages/stream",
        json={"content": "北极星项目的负责人是谁？"},
    )

    assert response.status_code == 200
    assert '"attachment_name": "project.md"' in response.text
    assert "[1]" in rag_app.state.model.calls[-1][0]["content"]
    history = (
        await rag_client.get(
            f"/api/conversations/{conversation_id}/messages"
        )
    ).json()["items"]
    assert history[-1]["citations"][0]["attachment_name"] == "project.md"


@pytest.mark.asyncio
async def test_chat_prompt_includes_content_beyond_preview(
    rag_app,
    rag_client: AsyncClient,
):
    await rag_client.post(
        "/api/auth/register",
        json={
            "email": "long-document@example.com",
            "display_name": "Long document",
            "password": "correct-horse-battery",
        },
    )
    conversation_id = (
        await rag_client.post("/api/conversations", json={})
    ).json()["id"]
    content = (
        "教育与研究经历：" + "环境工程实验与项目描述。" * 30
        + "求职意向：环境检测工程师。"
    )
    uploaded = (
        await rag_client.post(
            f"/api/conversations/{conversation_id}/attachments",
            files={
                "file": (
                    "resume.md",
                    content.encode(),
                    "text/markdown",
                )
            },
        )
    ).json()

    async with rag_app.state.sessionmaker() as session:
        attachment = await session.get(Attachment, UUID(uploaded["id"]))
        attachment.status = "ready"
        session.add(
            DocumentChunk(
                attachment_id=attachment.id,
                ordinal=0,
                content=content,
                search_text=searchable_text(content),
                char_count=len(content),
            )
        )
        await session.commit()

    response = await rag_client.post(
        f"/api/conversations/{conversation_id}/messages/stream",
        json={"content": "这份简历的求职意向是什么？"},
    )

    assert response.status_code == 200
    document_prompt = rag_app.state.model.calls[-1][0]["content"]
    assert "求职意向：环境检测工程师" in document_prompt
    assert "不要声称没有收到附件" in document_prompt


@pytest.mark.asyncio
async def test_chat_sends_ready_image_to_multimodal_model(
    rag_app,
    rag_client: AsyncClient,
):
    await rag_client.post(
        "/api/auth/register",
        json={
            "email": "image-context@example.com",
            "display_name": "Image context",
            "password": "correct-horse-battery",
        },
    )
    conversation_id = (
        await rag_client.post("/api/conversations", json={})
    ).json()["id"]
    uploaded = await rag_client.post(
        f"/api/conversations/{conversation_id}/attachments",
        files={
            "file": (
                "product.png",
                PNG_PIXEL,
                "image/png",
            )
        },
    )
    assert uploaded.status_code == 201

    response = await rag_client.post(
        f"/api/conversations/{conversation_id}/messages/stream",
        json={"content": "分析这张图片里的商品价格。"},
    )

    assert response.status_code == 200
    image = uploaded.json()
    assert f'"attachment_name": "product.png"' in response.text
    model_messages = rag_app.state.model.calls[-1]
    current_content = model_messages[-1]["content"]
    assert isinstance(current_content, list)
    assert any(part.get("type") == "text" for part in current_content)
    assert any(
        part.get("type") == "image_url"
        and part.get("image_url", {}).get("url", "").startswith(
            "data:image/"
        )
        for part in current_content
    )
    history = (
        await rag_client.get(
            f"/api/conversations/{conversation_id}/messages"
        )
    ).json()["items"]
    image_citation = history[-1]["citations"][0]
    assert image_citation["attachment_id"] == image["id"]
    assert image_citation["kind"] == "image"


@pytest.mark.asyncio
async def test_scanned_pdf_is_sent_to_multimodal_model(
    rag_app,
    rag_client: AsyncClient,
):
    await rag_client.post(
        "/api/auth/register",
        json={
            "email": "scanned-pdf@example.com",
            "display_name": "Scanned PDF",
            "password": "correct-horse-battery",
        },
    )
    conversation_id = (
        await rag_client.post("/api/conversations", json={})
    ).json()["id"]
    pdf_buffer = io.BytesIO()
    pdf = canvas.Canvas(pdf_buffer, pagesize=(300, 200))
    pdf.setFillColor("#336699")
    pdf.rect(0, 0, 300, 200, fill=1, stroke=0)
    pdf.save()
    uploaded = (
        await rag_client.post(
            f"/api/conversations/{conversation_id}/attachments",
            files={
                "file": (
                    "scanned-menu.pdf",
                    pdf_buffer.getvalue(),
                    "application/pdf",
                )
            },
        )
    ).json()

    status = await ingest_attachment(
        UUID(uploaded["id"]),
        rag_app.state.sessionmaker,
        rag_app.state.storage,
    )
    assert status == "ready"

    response = await rag_client.post(
        f"/api/conversations/{conversation_id}/messages/stream",
        json={"content": "分析这份扫描菜单里的价格。"},
    )

    assert response.status_code == 200
    assert '"attachment_name": "scanned-menu.pdf"' in response.text
    current_content = rag_app.state.model.calls[-1][-1]["content"]
    assert isinstance(current_content, list)
    assert any(part.get("type") == "image_url" for part in current_content)
    assert any(
        part.get("type") == "text"
        and "scanned-menu.pdf" in part.get("text", "")
        for part in current_content
    )


@pytest.mark.asyncio
async def test_image_only_docx_is_sent_to_multimodal_model(
    rag_app,
    rag_client: AsyncClient,
):
    await rag_client.post(
        "/api/auth/register",
        json={
            "email": "image-docx@example.com",
            "display_name": "Image DOCX",
            "password": "correct-horse-battery",
        },
    )
    conversation_id = (
        await rag_client.post("/api/conversations", json={})
    ).json()["id"]
    image_buffer = io.BytesIO()
    Image.new("RGB", (320, 200), "#993366").save(
        image_buffer,
        format="PNG",
    )
    image_buffer.seek(0)
    docx_buffer = io.BytesIO()
    document = Document()
    document.add_picture(image_buffer, width=Inches(2))
    document.save(docx_buffer)
    uploaded = (
        await rag_client.post(
            f"/api/conversations/{conversation_id}/attachments",
            files={
                "file": (
                    "scanned-offer.docx",
                    docx_buffer.getvalue(),
                    (
                        "application/vnd.openxmlformats-officedocument."
                        "wordprocessingml.document"
                    ),
                )
            },
        )
    ).json()

    status = await ingest_attachment(
        UUID(uploaded["id"]),
        rag_app.state.sessionmaker,
        rag_app.state.storage,
    )
    assert status == "ready"

    response = await rag_client.post(
        f"/api/conversations/{conversation_id}/messages/stream",
        json={"content": "分析这份图片型报价单。"},
    )

    assert response.status_code == 200
    assert '"attachment_name": "scanned-offer.docx"' in response.text
    current_content = rag_app.state.model.calls[-1][-1]["content"]
    assert isinstance(current_content, list)
    assert any(part.get("type") == "image_url" for part in current_content)
