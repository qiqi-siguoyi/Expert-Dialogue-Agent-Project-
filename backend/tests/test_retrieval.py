from uuid import UUID

import pytest
from httpx import AsyncClient

from app.models import Attachment, DocumentChunk
from app.services.retrieval import bm25_rank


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
