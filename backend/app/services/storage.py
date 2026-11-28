import uuid
from pathlib import Path
from typing import Protocol

from fastapi import HTTPException

DOCUMENT_TYPES = {
    ".pdf": {"application/pdf"},
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/octet-stream",
    },
    ".txt": {"text/plain", "application/octet-stream"},
    ".md": {"text/markdown", "text/plain", "application/octet-stream"},
}
IMAGE_TYPES = {
    ".png": {"image/png"},
    ".jpg": {"image/jpeg"},
    ".jpeg": {"image/jpeg"},
    ".webp": {"image/webp"},
    ".gif": {"image/gif"},
}


class ObjectStorage(Protocol):
    async def ensure_bucket(self) -> None:
        pass

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        pass

    async def get(self, key: str) -> bytes:
        pass

    async def delete(self, key: str) -> None:
        pass


class DocumentQueue(Protocol):
    async def enqueue(self, attachment_id: uuid.UUID) -> None:
        pass

    async def enqueue_memory(self, conversation_id: uuid.UUID) -> None:
        pass


def validate_upload(
    filename: str | None,
    content_type: str | None,
    size: int,
    max_mb: int,
) -> tuple[str, str]:
    if not filename or not Path(filename).name:
        raise HTTPException(status_code=400, detail="文件名不能为空")
    if size <= 0 or size > max_mb * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail=f"文件大小必须在 1 字节到 {max_mb} MB 之间",
        )

    suffix = Path(filename).suffix.lower()
    normalized_type = (content_type or "").split(";", 1)[0].strip().lower()
    if suffix in DOCUMENT_TYPES:
        if normalized_type not in DOCUMENT_TYPES[suffix]:
            raise HTTPException(status_code=415, detail="文件类型不受支持")
        return "document", suffix
    if suffix in IMAGE_TYPES:
        if normalized_type not in IMAGE_TYPES[suffix]:
            raise HTTPException(status_code=415, detail="文件类型不受支持")
        return "image", suffix
    raise HTTPException(status_code=415, detail="文件类型不受支持")
