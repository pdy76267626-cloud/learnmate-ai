"""학습 통계. 모든 수치는 SQL로 계산하고, LLM은 이 수치를 해석해 조언만 한다."""

import uuid

from sqlalchemy import Integer, case, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Document, Question, Quiz, QuizAttempt, QuizAttemptSet
from app.schemas.analytics import (
    ConceptStat,
    DocumentStat,
    Overview,
    StatsOut,
    Thresholds,
    TrendPoint,
)
from app.services.wrong_notes import list_wrong_notes


def _ratio(correct: int, total: int) -> float:
    return round(correct / total, 3) if total else 0.0


def compute_stats(db: Session, user_id: uuid.UUID) -> StatsOut:
    correct_sum = func.sum(case((QuizAttempt.is_correct.is_(True), 1), else_=0).cast(Integer))

    by_concept = db.execute(
        select(Question.concept, func.count(), correct_sum, func.max(QuizAttempt.attempted_at))
        .join(Question, Question.id == QuizAttempt.question_id)
        .where(QuizAttempt.user_id == user_id)
        .group_by(Question.concept)
    ).all()
    concepts = []
    for concept, n, ok, last in by_concept:
        n, ok = int(n), int(ok)
        enough = n >= settings.weak_min_attempts
        acc = _ratio(ok, n)
        concepts.append(
            ConceptStat(
                concept=concept, attempts=n, correct=ok, accuracy=acc, last_attempted_at=last,
                weak=enough and acc < settings.weak_accuracy, enough_data=enough,
            )
        )
    # 취약 개념 먼저 → 그다음 정답률 낮은 순 → 많이 푼 순
    concepts.sort(key=lambda c: (not c.weak, c.accuracy, -c.attempts, c.concept))

    by_doc = db.execute(
        select(Quiz.document_id, Document.title, func.count(), correct_sum)
        .select_from(QuizAttempt)
        .join(Question, Question.id == QuizAttempt.question_id)
        .join(Quiz, Quiz.id == Question.quiz_id)
        .outerjoin(Document, Document.id == Quiz.document_id)
        .where(QuizAttempt.user_id == user_id)
        .group_by(Quiz.document_id, Document.title)
    ).all()
    documents = [
        DocumentStat(
            document_id=did, title=title or "(삭제된 자료)", attempts=int(n), correct=int(ok), accuracy=_ratio(int(ok), int(n))
        )
        for did, title, n, ok in by_doc
    ]
    documents.sort(key=lambda d: (d.accuracy, -d.attempts, d.title))

    # 추이는 퀴즈 전체 풀이만 쓴다(오답 다시 풀기는 일부 문제만 풀어 점수를 비교할 수 없다)
    recent = db.scalars(
        select(QuizAttemptSet)
        .where(QuizAttemptSet.user_id == user_id, QuizAttemptSet.kind == "full")
        .order_by(QuizAttemptSet.submitted_at.desc(), QuizAttemptSet.id)
        .limit(settings.trend_points)
    ).all()
    trend = [
        TrendPoint(
            attempt_set_id=a.id, score=a.score, total=a.total, accuracy=_ratio(a.score, a.total), submitted_at=a.submitted_at
        )
        for a in reversed(recent)
    ]

    total = sum(c.attempts for c in concepts)
    correct = sum(c.correct for c in concepts)
    full_sets = db.scalar(
        select(func.count()).select_from(QuizAttemptSet).where(
            QuizAttemptSet.user_id == user_id, QuizAttemptSet.kind == "full"
        )
    )
    overview = Overview(
        total_answers=total,
        correct_answers=correct,
        accuracy=_ratio(correct, total) if total else None,
        quiz_attempts=int(full_sets or 0),
        documents=int(db.scalar(select(func.count()).select_from(Document).where(Document.user_id == user_id)) or 0),
        quizzes=int(
            db.scalar(
                select(func.count()).select_from(Quiz).where(Quiz.user_id == user_id, Quiz.status == "completed")
            )
            or 0
        ),
        open_wrong=list_wrong_notes(db, user_id, state="open", limit=1).counts.open,
    )
    return StatsOut(
        overview=overview,
        concepts=concepts,
        documents=documents,
        trend=trend,
        thresholds=Thresholds(
            weak_accuracy=settings.weak_accuracy,
            weak_min_attempts=settings.weak_min_attempts,
            advice_min_answers=settings.advice_min_answers,
        ),
    )
