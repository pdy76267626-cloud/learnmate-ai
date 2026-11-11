import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class QuizGenerateRequest(BaseModel):
    document_id: uuid.UUID
    count: int = Field(default=5, ge=3, le=10)
    difficulty: Literal["easy", "medium", "hard"] = "medium"


class QuizOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    document_id: uuid.UUID | None
    title: str
    difficulty: str
    question_count: int
    status: str
    error: str | None
    created_at: datetime


class QuestionOut(BaseModel):
    """풀이 화면용. 정답(correct_answer)·해설·근거는 의도적으로 포함하지 않는다 (채점은 서버에서만)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    position: int
    question_text: str
    options: list[str]
    concept: str


class QuizDetailOut(QuizOut):
    questions: list[QuestionOut]
