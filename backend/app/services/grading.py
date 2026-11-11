"""서버 채점. 정답은 DB의 questions.correct_answer 로만 판정하고, 클라이언트가 보낸 값은 '고른 보기'뿐이다."""

import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Document, DocumentChunk, Question, Quiz, QuizAttempt, QuizAttemptSet
from app.schemas.attempts import AnswerIn, AttemptResult, ResultItem, SourceRef


def submit_attempt(db: Session, user_id: uuid.UUID, quiz: Quiz, answers: list[AnswerIn]) -> AttemptResult:
    if quiz.status != "completed":
        raise HTTPException(status.HTTP_409_CONFLICT, "문제가 모두 만들어진 퀴즈만 풀 수 있습니다.")
    questions = db.scalars(select(Question).where(Question.quiz_id == quiz.id)).all()
    qmap = {q.id: q for q in questions}
    ids = [a.question_id for a in answers]
    if len(set(ids)) != len(ids):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "같은 문제에 대한 답이 중복되었습니다.")
    if not set(ids) <= set(qmap):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "이 퀴즈에 없는 문제가 포함되어 있습니다.")
    if set(ids) != set(qmap):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "모든 문제에 답한 뒤 제출할 수 있습니다.")
    done = db.scalar(
        select(func.count()).select_from(QuizAttemptSet).where(
            QuizAttemptSet.quiz_id == quiz.id, QuizAttemptSet.user_id == user_id, QuizAttemptSet.kind == "full"
        )
    )
    if (done or 0) >= settings.max_attempts_per_quiz:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"풀이 기록은 퀴즈당 최대 {settings.max_attempts_per_quiz}개까지 저장됩니다."
        )

    aset = QuizAttemptSet(user_id=user_id, quiz_id=quiz.id, total=len(qmap), score=0)
    db.add(aset)
    db.flush()
    score = 0
    for a in answers:
        correct = a.selected == qmap[a.question_id].correct_answer
        score += correct
        db.add(
            QuizAttempt(
                attempt_set_id=aset.id,
                user_id=user_id,
                question_id=a.question_id,
                selected_answer=a.selected,
                is_correct=correct,
            )
        )
    aset.score = score
    db.commit()
    db.refresh(aset)
    return build_result(db, user_id, aset)


def build_result(db: Session, user_id: uuid.UUID, aset: QuizAttemptSet) -> AttemptResult:
    rows = db.execute(
        select(QuizAttempt, Question, DocumentChunk.page, Document.title)
        .join(Question, Question.id == QuizAttempt.question_id)
        .outerjoin(DocumentChunk, DocumentChunk.id == Question.source_chunk_id)
        .outerjoin(Document, Document.id == DocumentChunk.document_id)
        .where(QuizAttempt.attempt_set_id == aset.id, QuizAttempt.user_id == user_id)
        .order_by(Question.position)
    ).all()
    items = [
        ResultItem(
            question_id=q.id,
            position=q.position,
            question_text=q.question_text,
            options=list(q.options),
            concept=q.concept,
            selected=a.selected_answer,
            correct_answer=q.correct_answer,
            is_correct=a.is_correct,
            explanation=q.explanation,
            source=SourceRef(document_title=title, page=page) if (title or page) else None,
        )
        for a, q, page, title in rows
    ]
    return AttemptResult(
        id=aset.id, quiz_id=aset.quiz_id, score=aset.score, total=aset.total, submitted_at=aset.submitted_at, items=items
    )
