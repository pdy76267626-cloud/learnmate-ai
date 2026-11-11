"""오답 노트: quiz_attempts 에서 '한 번이라도 틀린 문제'를 모아 보여준다.

별도 테이블 없이 풀이 기록에서 계산하므로 기록과 어긋날 일이 없다.
- 미해결(open): 가장 최근 풀이에서 틀린 문제
- 해결됨(resolved): 틀린 적은 있지만 가장 최근 풀이에서는 맞힌 문제
"""

import uuid

from fastapi import HTTPException, status
from sqlalchemy import Integer, case, func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Document, DocumentChunk, Question, Quiz, QuizAttempt, QuizAttemptSet
from app.schemas.attempts import AnswerIn, ResultItem, SourceRef
from app.schemas.wrong_notes import (
    RetryResult,
    WrongNoteCounts,
    WrongNoteList,
    WrongNoteOut,
)


def _base_query(user_id: uuid.UUID):
    """문제별 집계 + 가장 최근 풀이를 한 행으로 만든 서브쿼리."""
    latest = (
        select(
            QuizAttempt.question_id.label("question_id"),
            QuizAttempt.selected_answer.label("last_selected"),
            QuizAttempt.is_correct.label("last_correct"),
            QuizAttempt.attempted_at.label("last_attempted_at"),
        )
        .where(QuizAttempt.user_id == user_id)
        .ext(distinct_on(QuizAttempt.question_id))  # 문제마다 가장 최근 풀이 1건
        .order_by(QuizAttempt.question_id, QuizAttempt.attempted_at.desc(), QuizAttempt.id.desc())
        .subquery()
    )
    stats = (
        select(
            QuizAttempt.question_id.label("question_id"),
            func.count().label("attempt_count"),
            func.sum(case((QuizAttempt.is_correct.is_(False), 1), else_=0).cast(Integer)).label("wrong_count"),
        )
        .where(QuizAttempt.user_id == user_id)
        .group_by(QuizAttempt.question_id)
        .having(func.sum(case((QuizAttempt.is_correct.is_(False), 1), else_=0).cast(Integer)) > 0)
        .subquery()
    )
    return (
        select(
            Question,
            Quiz.title.label("quiz_title"),
            Quiz.document_id.label("document_id"),
            DocumentChunk.page.label("page"),
            Document.title.label("doc_title"),
            latest.c.last_selected,
            latest.c.last_correct,
            latest.c.last_attempted_at,
            stats.c.attempt_count,
            stats.c.wrong_count,
        )
        .join(stats, stats.c.question_id == Question.id)
        .join(latest, latest.c.question_id == Question.id)
        .join(Quiz, Quiz.id == Question.quiz_id)
        .outerjoin(DocumentChunk, DocumentChunk.id == Question.source_chunk_id)
        .outerjoin(Document, Document.id == DocumentChunk.document_id)
        .where(Quiz.user_id == user_id)
    )


def _to_out(row) -> WrongNoteOut:
    q = row.Question
    return WrongNoteOut(
        question_id=q.id,
        quiz_id=q.quiz_id,
        quiz_title=row.quiz_title,
        document_id=row.document_id,
        question_text=q.question_text,
        options=list(q.options),
        concept=q.concept,
        correct_answer=q.correct_answer,
        explanation=q.explanation,
        source=SourceRef(document_title=row.doc_title, page=row.page) if (row.doc_title or row.page) else None,
        last_selected=row.last_selected,
        wrong_count=int(row.wrong_count),
        attempt_count=int(row.attempt_count),
        last_attempted_at=row.last_attempted_at,
        resolved=bool(row.last_correct),
    )


def list_wrong_notes(
    db: Session,
    user_id: uuid.UUID,
    *,
    state: str = "open",
    concept: str | None = None,
    document_id: uuid.UUID | None = None,
    limit: int = 100,
    offset: int = 0,
) -> WrongNoteList:
    rows = db.execute(_base_query(user_id).order_by(Question.concept, Question.position)).all()
    items = [_to_out(r) for r in rows]
    counts = WrongNoteCounts(
        open=sum(1 for i in items if not i.resolved), resolved=sum(1 for i in items if i.resolved)
    )
    concepts = sorted({i.concept for i in items})
    picked = [
        i
        for i in items
        if (state == "all" or (state == "resolved") == i.resolved)
        and (concept is None or i.concept == concept)
        and (document_id is None or i.document_id == document_id)
    ]
    # 미해결은 많이 틀린 것부터, 그다음 최근에 푼 것부터
    picked.sort(key=lambda i: (i.resolved, -i.wrong_count, -i.last_attempted_at.timestamp()))
    return WrongNoteList(counts=counts, concepts=concepts, total=len(picked), items=picked[offset : offset + limit])


def retry_wrong_notes(db: Session, user_id: uuid.UUID, answers: list[AnswerIn]) -> RetryResult:
    """오답 노트에서 틀린 문제만 다시 풀기. 서버가 채점하고 퀴즈별로 'retry' 풀이 기록을 남긴다."""
    ids = [a.question_id for a in answers]
    if len(set(ids)) != len(ids):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "같은 문제에 대한 답이 중복되었습니다.")
    # 내 오답 노트(한 번이라도 틀린 문제)에 있는 문제만 허용: 남의 문제나 아직 안 푼 문제는 채점하지 않는다
    rows = db.execute(_base_query(user_id).where(Question.id.in_(ids))).all()
    notes = {r.Question.id: r for r in rows}
    if set(ids) != set(notes):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "오답 노트에 없는 문제가 포함되어 있습니다.")

    by_quiz: dict[uuid.UUID, list[AnswerIn]] = {}
    for a in answers:
        by_quiz.setdefault(notes[a.question_id].Question.quiz_id, []).append(a)
    for quiz_id in by_quiz:
        sets = db.scalar(
            select(func.count()).select_from(QuizAttemptSet).where(
                QuizAttemptSet.quiz_id == quiz_id, QuizAttemptSet.user_id == user_id
            )
        )
        if (sets or 0) >= settings.max_attempts_per_quiz * 2:
            raise HTTPException(status.HTTP_409_CONFLICT, "이 퀴즈의 풀이 기록이 너무 많이 쌓였습니다.")

    score = 0
    items: list[ResultItem] = []
    for quiz_id, group in by_quiz.items():
        aset = QuizAttemptSet(user_id=user_id, quiz_id=quiz_id, kind="retry", total=len(group), score=0)
        db.add(aset)
        db.flush()
        for a in group:
            row = notes[a.question_id]
            q = row.Question
            correct = a.selected == q.correct_answer
            score += correct
            aset.score += correct
            db.add(
                QuizAttempt(
                    attempt_set_id=aset.id,
                    user_id=user_id,
                    question_id=q.id,
                    selected_answer=a.selected,
                    is_correct=correct,
                )
            )
    db.commit()
    for a in answers:  # 요청한 순서대로 결과를 돌려준다
        row = notes[a.question_id]
        q = row.Question
        items.append(
            ResultItem(
                question_id=q.id,
                position=q.position,
                question_text=q.question_text,
                options=list(q.options),
                concept=q.concept,
                selected=a.selected,
                correct_answer=q.correct_answer,
                is_correct=a.selected == q.correct_answer,
                explanation=q.explanation,
                source=SourceRef(document_title=row.doc_title, page=row.page) if (row.doc_title or row.page) else None,
            )
        )
    return RetryResult(score=score, total=len(answers), items=items)
