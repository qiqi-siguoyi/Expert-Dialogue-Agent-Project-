import json
from datetime import UTC, datetime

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
) -> list[dict[str, str]]:
    budget = MODEL_CONTEXT_CHAR_BUDGET - len(system_prompt)
    selected: list[dict[str, str]] = []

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
    selected.append({"role": "user", "content": current_content})
    return [{"role": "system", "content": system_prompt}, *selected]


def utcnow_naive() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)
