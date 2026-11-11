import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AnswerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")  # is_correct 같은 값을 클라이언트가 끼워 넣을 수 없다

    question_id: uuid.UUID
    selected: int = Field(ge=0, le=3, description="고른 보기 위치(0~3)")


class AttemptSubmit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answers: list[AnswerIn] = Field(min_length=1, max_length=50)


class SourceRef(BaseModel):
    document_title: str | None
    page: int | None


class ResultItem(BaseModel):
    question_id: uuid.UUID
    position: int
    question_text: str
    options: list[str]
    concept: str
    selected: int
    correct_answer: int
    is_correct: bool
    explanation: str | None
    source: SourceRef | None


class AttemptSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    quiz_id: uuid.UUID
    score: int
    total: int
    submitted_at: datetime


class AttemptResult(AttemptSummary):
    """제출 이후에만 만들어지는 응답. 정답·해설은 여기서만 공개된다."""

    items: list[ResultItem]
