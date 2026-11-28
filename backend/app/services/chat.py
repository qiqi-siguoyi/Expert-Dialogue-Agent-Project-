import json
from datetime import UTC, datetime
from typing import Any

from app.models import Message

BASE_SYSTEM_PROMPT = (
    "You are a helpful, accurate assistant. Answer clearly in the user's "
    "language. When document context is supplied, rely on it first and cite "
    "the relevant numbered sources."
)
MODEL_CONTEXT_CHAR_BUDGET = 28_000


def encode_sse(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


def title_from_message(content: str) -> str:
    title = "".join(content.split())[:30]
    return title or "新对话"


def build_model_messages(
    history: list[Message],
    current_user_message: Message,
    system_prompt: str = BASE_SYSTEM_PROMPT,
    current_user_parts: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    budget = MODEL_CONTEXT_CHAR_BUDGET - len(system_prompt)
    selected: list[dict[str, Any]] = []

    current_content = current_user_message.content
    budget -= len(current_content)

    for message in history:
        if message.id == current_user_message.id:
            continue
        if budget - len(message.content) < 0:
            break
        selected.append({"role": message.role, "content": message.content})
        budget -= len(message.content)

    selected.reverse()
    content: str | list[dict[str, Any]] = current_content
    if current_user_parts:
        content = [
            {"type": "text", "text": current_content},
            *current_user_parts,
        ]
    selected.append({"role": "user", "content": content})
    return [{"role": "system", "content": system_prompt}, *selected]


def utcnow_naive() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)
