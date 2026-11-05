import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

SUBJECTS = ("Python", "AI/ML", "Deep Learning", "RAG/LLM", "Computer Vision", "기타")


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    file_type: str
    subject: str
    status: str
    error_message: str | None
    chunk_count: int
    concepts: list[str]
    created_at: datetime


class DocumentStatusOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: str
    error_message: str | None
    chunk_count: int
