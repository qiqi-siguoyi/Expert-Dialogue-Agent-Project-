import base64
import io
import uuid
import zipfile
from dataclasses import dataclass
from typing import Any

import fitz
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Attachment, DocumentChunk
from app.services.retrieval import Citation


VISUAL_DOCUMENT_CONTENT = (
    "图片型文档：该文档没有可提取的文本层，聊天时会按页面图像进行分析。"
)


@dataclass
class VisualContext:
    citations: list[Citation]
    user_parts: list[dict[str, Any]]
    prompt_block: str


def prepare_image(
    data: bytes,
    *,
    max_dimension: int,
    jpeg_quality: int,
) -> tuple[bytes, str]:
    if max_dimension <= 0:
        raise ValueError("图片尺寸上限必须大于 0")
    if not 1 <= jpeg_quality <= 100:
        raise ValueError("JPEG 质量必须在 1 到 100 之间")
    try:
        with Image.open(io.BytesIO(data)) as source:
            image = ImageOps.exif_transpose(source)
            image.thumbnail(
                (max_dimension, max_dimension),
                Image.Resampling.LANCZOS,
            )
            if image.mode in {"RGBA", "LA"}:
                background = Image.new("RGB", image.size, "white")
                alpha = image.getchannel("A")
                background.paste(image.convert("RGB"), mask=alpha)
                image = background
            else:
                image = image.convert("RGB")
            output = io.BytesIO()
            image.save(
                output,
                format="JPEG",
                quality=jpeg_quality,
                optimize=True,
            )
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError) as exc:
        raise ValueError("图片无法读取或尺寸过大") from exc
    return output.getvalue(), "image/jpeg"


def render_document_pages(
    data: bytes,
    suffix: str,
    *,
    max_pages: int,
    dpi: int,
    max_dimension: int = 2048,
    jpeg_quality: int = 85,
) -> list[tuple[bytes, str]]:
    if max_pages <= 0:
        return []
    if suffix == ".pdf":
        try:
            document = fitz.open(stream=data, filetype="pdf")
            pages: list[tuple[bytes, str]] = []
            scale = max(dpi, 1) / 72
            for page_index in range(min(len(document), max_pages)):
                page = document.load_page(page_index)
                pixmap = page.get_pixmap(
                    matrix=fitz.Matrix(scale, scale),
                    alpha=False,
                )
                pages.append(
                    (
                        pixmap.tobytes("jpeg", jpg_quality=jpeg_quality),
                        "image/jpeg",
                    )
                )
            return pages
        except (RuntimeError, ValueError) as exc:
            raise ValueError("PDF 视觉页面渲染失败") from exc
        finally:
            if "document" in locals():
                document.close()
    if suffix == ".docx":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                names = sorted(
                    name
                    for name in archive.namelist()
                    if name.startswith("word/media/")
                    and not name.endswith("/")
                )
                pages = []
                for name in names[:max_pages]:
                    prepared, content_type = prepare_image(
                        archive.read(name),
                        max_dimension=max_dimension,
                        jpeg_quality=jpeg_quality,
                    )
                    pages.append((prepared, content_type))
                return pages
        except (OSError, ValueError, zipfile.BadZipFile) as exc:
            raise ValueError("DOCX 视觉页面渲染失败") from exc
    return []


def build_visual_system_prompt(citations: list[Citation]) -> str:
    if not citations:
        return ""
    lines = [
        "用户已在当前请求中附加图片或图片型文档。必须直接分析这些视觉材料，"
        "不要声称没有收到图片或无法查看图片。",
        "先陈述图片中可确认的信息；无法确认的字段要明确说明。",
        "引用图片信息时使用对应编号，例如 [1]。",
    ]
    for citation in citations:
        source = "用户上传图片" if citation.kind == "image" else "用户上传图片型文档"
        lines.append(f"[{citation.index}] {source}：{citation.attachment_name}")
    return "\n".join(lines)


async def load_image_context(
    session: AsyncSession,
    storage,
    conversation_id: uuid.UUID,
    *,
    first_index: int,
    max_images: int,
    detail: str,
    max_dimension: int,
    jpeg_quality: int,
    max_document_pages: int,
    document_dpi: int,
) -> VisualContext:
    if max_images <= 0:
        return VisualContext(citations=[], user_parts=[], prompt_block="")
    visual_document = exists(
        select(DocumentChunk.id).where(
            DocumentChunk.attachment_id == Attachment.id,
            DocumentChunk.content == VISUAL_DOCUMENT_CONTENT,
        )
    )
    statement = select(Attachment).where(
        Attachment.conversation_id == conversation_id,
        Attachment.status == "ready",
        or_(Attachment.kind == "image", visual_document),
    ).order_by(Attachment.created_at.desc())
    attachments = list((await session.scalars(statement)).all())

    citations: list[Citation] = []
    user_parts: list[dict[str, Any]] = []
    for attachment in attachments:
        if len(citations) >= max_images:
            break
        data = await storage.get(attachment.object_key)
        if attachment.kind == "image":
            pages = [
                prepare_image(
                    data,
                    max_dimension=max_dimension,
                    jpeg_quality=jpeg_quality,
                )
            ]
        else:
            pages = render_document_pages(
                data,
                suffix=f".{attachment.original_name.rsplit('.', 1)[-1].lower()}",
                max_pages=max_document_pages,
                dpi=document_dpi,
                max_dimension=max_dimension,
                jpeg_quality=jpeg_quality,
            )
        for page_index, (prepared, content_type) in enumerate(pages):
            if len(citations) >= max_images:
                break
            index = first_index + len(citations)
            data_url = (
                f"data:{content_type};base64,"
                + base64.b64encode(prepared).decode("ascii")
            )
            is_image = attachment.kind == "image"
            citations.append(
                Citation(
                    index=index,
                    attachment_id=attachment.id,
                    attachment_name=attachment.original_name,
                    ordinal=0 if is_image else page_index,
                    excerpt=(
                        f"用户上传图片：{attachment.original_name}"
                        if is_image
                        else (
                            f"用户上传图片型文档：{attachment.original_name}，"
                            f"第 {page_index + 1} 页"
                        )
                    ),
                    score=1.0,
                    kind=attachment.kind,
                )
            )
            label = (
                f"附件[{index}]，图片名：{attachment.original_name}"
                if is_image
                else (
                    f"附件[{index}]，图片型文档：{attachment.original_name}，"
                    f"第 {page_index + 1} 页"
                )
            )
            user_parts.extend(
                [
                    {"type": "text", "text": label},
                    {
                        "type": "image_url",
                        "image_url": {"url": data_url, "detail": detail},
                    },
                ]
            )
    return VisualContext(
        citations=citations,
        user_parts=user_parts,
        prompt_block=build_visual_system_prompt(citations),
    )
