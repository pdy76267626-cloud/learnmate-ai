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
    summary_status: str | None = None
    can_retry: bool = False  # 실패했지만 원본이 남아 있어 '다시 시도'가 가능
    created_at: datetime


class DocumentDetailOut(DocumentOut):
    """상세 화면용: 요약 본문까지 포함 (목록 응답은 가볍게 유지)."""

    summary: str | None = None
    summary_error: str | None = None


class DocumentStatusOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: str
    error_message: str | None
    chunk_count: int
