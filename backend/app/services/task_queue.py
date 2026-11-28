import uuid

from arq import ArqRedis


class ArqDocumentQueue:
    def __init__(self, pool: ArqRedis) -> None:
        self.pool = pool

    async def enqueue(self, attachment_id: uuid.UUID) -> None:
        await self.pool.enqueue_job("process_attachment", str(attachment_id))

    async def enqueue_memory(self, conversation_id: uuid.UUID) -> None:
        await self.pool.enqueue_job(
            "summarize_conversation",
            str(conversation_id),
        )
