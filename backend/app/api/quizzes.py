import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.ratelimit import check_ai_rate_limit
from app.database.session import get_db
from app.models import Question, Quiz, QuizAttemptSet, User
from app.schemas.attempts import AttemptResult, AttemptSubmit, AttemptSummary
from app.schemas.quizzes import QuizDetailOut, QuizGenerateRequest, QuizOut
from app.services.document_service import get_owned_document
from app.services.grading import build_result, submit_attempt
from app.services.quiz_service import generate_quiz

router = APIRouter(prefix="/quizzes", tags=["quizzes"])


def _owned_quiz(db: Session, user_id: uuid.UUID, quiz_id: uuid.UUID) -> Quiz:
    q = db.scalar(select(Quiz).where(Quiz.id == quiz_id, Quiz.user_id == user_id))
    if q is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "퀴즈를 찾을 수 없습니다.")
    return q


@router.post("/generate", response_model=QuizOut, status_code=status.HTTP_202_ACCEPTED)
def generate(
    body: QuizGenerateRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """문제 생성을 백그라운드로 시작한다. 진행 상태는 GET /quizzes/{id} 의 status 로 확인."""
    doc = get_owned_document(db, user.id, body.document_id)
    if doc.status != "completed":
        raise HTTPException(status.HTTP_409_CONFLICT, "처리가 완료된 자료로만 문제를 만들 수 있습니다.")
    if not doc.concepts:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "먼저 AI 요약을 만들어 핵심 개념을 추출해 주세요. 문제는 핵심 개념을 바탕으로 만듭니다."
        )
    busy = db.scalar(
        select(func.count()).select_from(Quiz).where(Quiz.document_id == doc.id, Quiz.status == "generating")
    )
    if busy:
        raise HTTPException(status.HTTP_409_CONFLICT, "이미 이 자료의 문제를 만드는 중입니다.")
    total = db.scalar(select(func.count()).select_from(Quiz).where(Quiz.user_id == user.id)) or 0
    if total >= settings.max_quizzes_per_user:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"퀴즈는 최대 {settings.max_quizzes_per_user}개까지 보관할 수 있습니다. 안 쓰는 퀴즈를 삭제해 주세요.",
        )
    check_ai_rate_limit(user.id)
    quiz = Quiz(
        user_id=user.id,
        document_id=doc.id,
        title=f"{doc.title} 퀴즈",
        difficulty=body.difficulty,
        status="generating",
    )
    db.add(quiz)
    db.commit()
    db.refresh(quiz)
    background_tasks.add_task(generate_quiz, quiz.id, body.count, body.difficulty)
    return quiz


@router.get("", response_model=list[QuizOut])
def list_quizzes(
    document_id: uuid.UUID | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = select(Quiz).where(Quiz.user_id == user.id).order_by(Quiz.created_at.desc())
    if document_id:
        q = q.where(Quiz.document_id == document_id)
    return db.scalars(q).all()


@router.get("/{quiz_id}", response_model=QuizDetailOut)
def get_quiz(quiz_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    quiz = _owned_quiz(db, user.id, quiz_id)
    questions = db.scalars(
        select(Question).where(Question.quiz_id == quiz.id).order_by(Question.position)
    ).all()
    return QuizDetailOut.model_validate({**QuizOut.model_validate(quiz).model_dump(), "questions": questions})


@router.post("/{quiz_id}/attempts", response_model=AttemptResult, status_code=status.HTTP_201_CREATED)
def submit(
    quiz_id: uuid.UUID,
    body: AttemptSubmit,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """답안을 제출하면 서버가 채점하고, 그 결과(정답·해설 포함)를 돌려준다."""
    return submit_attempt(db, user.id, _owned_quiz(db, user.id, quiz_id), body.answers)


@router.get("/{quiz_id}/attempts", response_model=list[AttemptSummary])
def list_attempts(quiz_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    quiz = _owned_quiz(db, user.id, quiz_id)
    return db.scalars(
        select(QuizAttemptSet)
        .where(
            QuizAttemptSet.quiz_id == quiz.id, QuizAttemptSet.user_id == user.id, QuizAttemptSet.kind == "full"
        )
        .order_by(QuizAttemptSet.submitted_at.desc(), QuizAttemptSet.id)
    ).all()


@router.get("/attempts/{attempt_id}", response_model=AttemptResult)
def get_attempt(attempt_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    aset = db.scalar(
        select(QuizAttemptSet).where(QuizAttemptSet.id == attempt_id, QuizAttemptSet.user_id == user.id)
    )
    if aset is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "풀이 기록을 찾을 수 없습니다.")
    return build_result(db, user.id, aset)


@router.delete("/{quiz_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_quiz(quiz_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(_owned_quiz(db, user.id, quiz_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
