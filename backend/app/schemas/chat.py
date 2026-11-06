import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.ai import SourceOut


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: str  # user | assistant
    content: str
    status: str | None
    sources: list[SourceOut]
    created_at: datetime


class SessionOut(BaseModel):
    id: uuid.UUID
    title: str
    created_at: datetime
    last_message_at: datetime


class SessionDetail(BaseModel):
    id: uuid.UUID
    title: str
    messages: list[MessageOut]
