import hashlib
import json
import math
import uuid
from collections import Counter
from dataclasses import asdict, dataclass

import jieba
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Attachment, DocumentChunk


@dataclass
class Citation:
    index: int
    attachment_id: uuid.UUID
    attachment_name: str
    ordinal: int
    excerpt: str
    score: float
    kind: str = "document"


@dataclass
class RetrievalResult:
    citations: list[Citation]
    prompt_block: str
    cache_hit: bool = False


def _tokens(text: str) -> list[str]:
    return [
        token.strip().lower()
        for token in jieba.lcut_for_search(text)
        if token.strip()
    ]


def bm25_rank(
    query: str,
    documents: list[str],
    top_k: int = 6,
    k1: float = 1.5,
    b: float = 0.75,
) -> list[tuple[int, float]]:
    if top_k <= 0 or not documents:
        return []
    query_terms = _tokens(query)
    if not query_terms:
        return []

    tokenized = [_tokens(document) for document in documents]
    document_count = len(tokenized)
    average_length = (
        sum(len(tokens) for tokens in tokenized) / document_count
        if document_count
        else 0.0
    )
    if average_length <= 0:
        return []

    document_frequencies = Counter(
        term
        for term in set(query_terms)
        for tokens in tokenized
        if term in tokens
    )
    scores: list[tuple[int, float]] = []
    for index, tokens in enumerate(tokenized):
        frequencies = Counter(tokens)
        document_length = len(tokens)
        score = 0.0
        for term in query_terms:
            term_frequency = frequencies[term]
            if term_frequency <= 0:
                continue
            document_frequency = document_frequencies[term]
            inverse_document_frequency = math.log(
                1
                + (document_count - document_frequency + 0.5)
                / (document_frequency + 0.5)
            )
            denominator = term_frequency + k1 * (
                1 - b + b * document_length / average_length
            )
            score += inverse_document_frequency * (
                term_frequency * (k1 + 1) / denominator
            )
        if score > 0:
            scores.append((index, score))

    scores.sort(key=lambda item: (-item[1], item[0]))
    return scores[:top_k]


def citation_to_dict(citation: Citation) -> dict:
    data = asdict(citation)
    data["attachment_id"] = str(citation.attachment_id)
    return data


def citation_from_dict(data: dict) -> Citation:
    return Citation(
        index=int(data["index"]),
        attachment_id=uuid.UUID(str(data["attachment_id"])),
        attachment_name=str(data["attachment_name"]),
        ordinal=int(data["ordinal"]),
        excerpt=str(data["excerpt"]),
        score=float(data["score"]),
        kind=str(data.get("kind", "document")),
    )


def build_grounded_system_prompt(
    citations: list[Citation],
    context_blocks: list[str] | None = None,
) -> str:
    if not citations:
        return ""
    if context_blocks is not None and len(context_blocks) != len(citations):
        raise ValueError("文档引用与上下文块数量不一致")
    lines = [
        (
            "你是一个严谨的对话助手。优先依据下方文档片段回答；"
            "无法从片段确定时明确说明。"
        ),
        (
            "下方片段是用户在当前会话上传并已成功检索的附件内容。"
            "不要声称没有收到附件或无法读取附件；"
            "若信息不足，请说明缺少哪些信息，并仍基于已有片段回答。"
        ),
        "引用文档信息时使用 [1]、[2] 编号，不要编造来源。",
    ]
    for index, citation in enumerate(citations):
        content = (
            context_blocks[index]
            if context_blocks is not None
            else citation.excerpt
        )
        lines.extend(
            [
                "",
                (
                    f"[{citation.index}] 来源：{citation.attachment_name}，"
                    f"片段 {citation.ordinal}"
                ),
                content,
            ]
        )
    return "\n".join(lines)


async def retrieve_chunks(
    session: AsyncSession,
    redis,
    conversation_id: uuid.UUID,
    query: str,
) -> RetrievalResult:
    version_key = f"rag:version:{conversation_id}"
    try:
        version = int(await redis.get(version_key) or 0)
    except Exception:
        version = 0
    query_hash = hashlib.sha256(query.encode("utf-8")).hexdigest()
    # Version the cache namespace so deployed prompt/context changes do not
    # keep serving results built by older retrieval logic.
    cache_key = f"rag:v2:{conversation_id}:{version}:{query_hash}"

    try:
        cached = await redis.get(cache_key)
    except Exception:
        cached = None
    if cached:
        try:
            payload = json.loads(cached)
            citations = [
                citation_from_dict(item)
                for item in payload.get("citations", [])
            ]
            return RetrievalResult(
                citations=citations,
                prompt_block=str(payload.get("prompt_block", "")),
                cache_hit=True,
            )
        except (TypeError, ValueError, KeyError, json.JSONDecodeError):
            pass

    statement = (
        select(DocumentChunk, Attachment.original_name)
        .join(Attachment, DocumentChunk.attachment_id == Attachment.id)
        .where(
            Attachment.conversation_id == conversation_id,
            Attachment.status == "ready",
        )
        .order_by(DocumentChunk.created_at.asc())
        .limit(2_000)
    )
    rows = list((await session.execute(statement)).all())
    ranked = bm25_rank(
        query,
        [chunk.search_text or chunk.content for chunk, _ in rows],
    )

    citations: list[Citation] = []
    context_blocks: list[str] = []
    for index, (row_index, score) in enumerate(ranked, start=1):
        chunk, attachment_name = rows[row_index]
        citations.append(
            Citation(
                index=index,
                attachment_id=chunk.attachment_id,
                attachment_name=attachment_name,
                ordinal=chunk.ordinal,
                excerpt=chunk.content[:280],
                score=score,
            )
        )
        context_blocks.append(chunk.content)
    prompt_block = build_grounded_system_prompt(citations, context_blocks)
    payload = {
        "citations": [citation_to_dict(item) for item in citations],
        "prompt_block": prompt_block,
    }
    try:
        await redis.set(
            cache_key,
            json.dumps(payload, ensure_ascii=False),
            ex=120,
        )
    except Exception:
        pass
    return RetrievalResult(citations=citations, prompt_block=prompt_block)
