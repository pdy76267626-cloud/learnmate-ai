import uuid

from pydantic import BaseModel, Field, field_validator


def _strip_nonempty(v: str) -> str:
    v = v.strip()
    if not v:
        raise ValueError("내용을 입력하세요.")
    return v


class ChatRequest(BaseModel):
    question: str = Field(max_length=1000)
    session_id: uuid.UUID | None = None  # 없으면 새 대화를 만든다
    document_ids: list[uuid.UUID] | None = Field(default=None, max_length=20)

    _clean = field_validator("question")(_strip_nonempty)


class SearchRequest(BaseModel):
    query: str = Field(max_length=1000)
    document_ids: list[uuid.UUID] | None = Field(default=None, max_length=20)
    top_k: int | None = Field(default=None, ge=1, le=10)

    _clean = field_validator("query")(_strip_nonempty)


class SourceOut(BaseModel):
    document_id: uuid.UUID
    title: str
    page: int | None
    snippet: str
    score: float


class ChatResponse(BaseModel):
    session_id: uuid.UUID
    status: str  # answered | no_evidence | no_documents
    answer: str
    sources: list[SourceOut]
    top_score: float | None


class SearchResponse(BaseModel):
    threshold: float
    hits: list[SourceOut]
