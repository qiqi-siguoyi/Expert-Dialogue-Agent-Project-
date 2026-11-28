import pytest
from sqlalchemy import select

from app.models import Attachment, Conversation, DocumentChunk, Message, User


@pytest.mark.asyncio
async def test_conversation_cascades_messages_and_chunks(test_settings):
    from app.models.base import Base
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    engine = create_async_engine(test_settings.database_url)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    async with sessionmaker() as session:
        user = User(
            email="model@example.com",
            display_name="Model Test",
            password_hash="hash",
        )
        conversation = Conversation(user=user, title="Cascade")
        message = Message(
            conversation=conversation,
            role="user",
            content="hello",
            status="completed",
        )
        attachment = Attachment(
            conversation=conversation,
            user=user,
            original_name="notes.txt",
            content_type="text/plain",
            size_bytes=5,
            object_key="private/notes.txt",
            kind="document",
            status="ready",
        )
        chunk = DocumentChunk(
            attachment=attachment,
            ordinal=0,
            content="hello notes",
            search_text="hello notes",
            char_count=11,
        )
        session.add_all([user, message, chunk])
        await session.commit()
        await session.delete(conversation)
        await session.commit()

        result = await session.scalar(select(Message.id))
        assert result is None
    await engine.dispose()
