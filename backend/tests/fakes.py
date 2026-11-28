import uuid


class FakeObjectStorage:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.content_types: dict[str, str] = {}

    async def ensure_bucket(self) -> None:
        return None

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        self.objects[key] = data
        self.content_types[key] = content_type

    async def get(self, key: str) -> bytes:
        return self.objects[key]

    async def delete(self, key: str) -> None:
        self.objects.pop(key, None)


class FakeDocumentQueue:
    def __init__(self) -> None:
        self.jobs: list[uuid.UUID] = []
        self.memory_jobs: list[uuid.UUID] = []

    async def enqueue(self, attachment_id: uuid.UUID) -> None:
        self.jobs.append(attachment_id)

    async def enqueue_memory(self, conversation_id: uuid.UUID) -> None:
        self.memory_jobs.append(conversation_id)
