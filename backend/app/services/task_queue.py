import uuid

from arq import ArqRedis


class ArqDocumentQueue:
    def __init__(self, pool: ArqRedis) -> None:
        self.pool = pool

    async def enqueue(self, attachment_id: uuid.UUID) -> None:
        await self.pool.enqueue_job("ingest_document", str(attachment_id))
