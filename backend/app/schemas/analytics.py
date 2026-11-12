import uuid
from datetime import datetime

from pydantic import BaseModel


class Overview(BaseModel):
    total_answers: int  # 지금까지 푼 문제 수(다시 풀기 포함)
    correct_answers: int
    accuracy: float | None  # 0~1, 푼 문제가 없으면 None
    quiz_attempts: int  # 퀴즈 전체를 푼 횟수
    documents: int
    quizzes: int
    open_wrong: int  # 아직 해결 안 된 오답 수


class ConceptStat(BaseModel):
    concept: str
    attempts: int
    correct: int
    accuracy: float
    last_attempted_at: datetime
    weak: bool  # 최소 풀이 수 이상 + 정답률 기준 미만
    enough_data: bool  # False 면 풀이가 적어 판정을 보류


class DocumentStat(BaseModel):
    document_id: uuid.UUID | None  # 자료가 삭제됐으면 None
    title: str
    attempts: int
    correct: int
    accuracy: float


class TrendPoint(BaseModel):
    attempt_set_id: uuid.UUID
    score: int
    total: int
    accuracy: float
    submitted_at: datetime


class Thresholds(BaseModel):
    weak_accuracy: float
    weak_min_attempts: int
    advice_min_answers: int


class StatsOut(BaseModel):
    overview: Overview
    concepts: list[ConceptStat]  # 취약 개념이 먼저, 그다음 정답률 낮은 순
    documents: list[DocumentStat]
    trend: list[TrendPoint]  # 최근 풀이(오래된 순)
    thresholds: Thresholds


class WeakPointAdvice(BaseModel):
    concept: str
    advice: str


class AdviceContent(BaseModel):
    summary: str
    weak_points: list[WeakPointAdvice]
    next_steps: list[str]


class AdviceOut(BaseModel):
    advice: AdviceContent
    generated_at: datetime
    answers_at_generation: int
    stale: bool  # 조언을 만든 뒤 새로 푼 문제가 있으면 True
