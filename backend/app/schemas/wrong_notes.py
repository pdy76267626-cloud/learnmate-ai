import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.attempts import AnswerIn, ResultItem, SourceRef


class WrongNoteOut(BaseModel):
    """오답 노트 한 항목. 사용자가 이미 한 번 이상 풀어 정답·해설을 본 문제만 들어온다."""

    question_id: uuid.UUID
    quiz_id: uuid.UUID
    quiz_title: str
    document_id: uuid.UUID | None
    question_text: str
    options: list[str]
    concept: str
    correct_answer: int
    explanation: str | None
    source: SourceRef | None
    last_selected: int  # 가장 최근에 고른 보기
    wrong_count: int  # 지금까지 틀린 횟수
    attempt_count: int  # 지금까지 푼 횟수
    last_attempted_at: datetime
    resolved: bool  # 가장 최근 풀이에서 맞혔으면 True


class WrongNoteCounts(BaseModel):
    open: int
    resolved: int


class WrongNoteList(BaseModel):
    counts: WrongNoteCounts  # 필터와 무관한 전체 개수
    concepts: list[str]  # 필터 선택용: 오답이 있는 개념들
    total: int  # 현재 필터에 맞는 항목 수
    items: list[WrongNoteOut]


class RetrySubmit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answers: list[AnswerIn] = Field(min_length=1, max_length=30)


class RetryResult(BaseModel):
    score: int
    total: int
    items: list[ResultItem]


Status = Literal["open", "resolved", "all"]
