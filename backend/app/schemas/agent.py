import uuid

from pydantic import BaseModel


class AvailableAgent(BaseModel):
    id: uuid.UUID
    name: str
    description: str
    kind: str


class AvailableAgentList(BaseModel):
    items: list[AvailableAgent]
