import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.ratelimit import check_ai_rate_limit
from app.database.session import get_db
from app.models import ChatMessage, ChatSession, Document, User
from app.schemas.ai import ChatRequest, ChatResponse, SearchRequest, SearchResponse, SourceOut
from app.schemas.chat import MessageOut, SessionDetail, SessionOut
from app.services import embeddings
from app.services.extraction import ProcessingError
from app.services.llm import LLMError
from app.services.qa import answer_question, to_source
from app.services.retrieval import search_chunks

router = APIRouter(prefix="/ai", tags=["ai"])

TITLE_MAX = 40


def _validate_documents(db: Session, user_id: uuid.UUID, ids: list[uuid.UUID] | None):
    """지정한 문서가 모두 내 것이고 처리 완료 상태여야 한다. 남의 문서/없는 문서는 404로 통일."""
    if not ids:
        return None
    ids = list(dict.fromkeys(ids))
    docs = db.scalars(select(Document).where(Document.id.in_(ids), Document.user_id == user_id)).all()
    if len(docs) != len(ids):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "문서를 찾을 수 없습니다.")
    if any(d.status != "completed" for d in docs):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "처리가 완료되지 않은 문서가 포함되어 있습니다.")
    return ids


def _owned_session(db: Session, user_id: uuid.UUID, session_id: uuid.UUID) -> ChatSession:
    """남의 대화는 존재 여부도 숨기고 404."""
    s = db.scalar(select(ChatSession).where(ChatSession.id == session_id, ChatSession.user_id == user_id))
    if s is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "대화를 찾을 수 없습니다.")
    return s


def _unavailable(e: Exception) -> HTTPException:
    return HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(e))


def _title(question: str) -> str:
    q = " ".join(question.split())
    return q if len(q) <= TITLE_MAX else q[:TITLE_MAX].rstrip() + "…"


# ---------- 검색 / 질문 ----------


@router.post("/search", response_model=SearchResponse)
def search(
    body: SearchRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """검색 결과와 유사도 점수를 그대로 보여준다. (근거 부족 임계값 조정/디버깅용)"""
    ids = _validate_documents(db, user.id, body.document_ids)
    check_ai_rate_limit(user.id)
    try:
        qvec = embeddings.get_embedder().embed_query(body.query)
    except ProcessingError as e:
        raise _unavailable(e)
    hits = search_chunks(db, user.id, qvec, k=body.top_k, document_ids=ids)
    return SearchResponse(
        threshold=settings.relevance_threshold,
        hits=[SourceOut(**vars(to_source(h))) for h in hits],
    )


@router.post("/chat", response_model=ChatResponse)
def chat(body: ChatRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ids = _validate_documents(db, user.id, body.document_ids)
    session = _owned_session(db, user.id, body.session_id) if body.session_id else None
    check_ai_rate_limit(user.id)
    try:
        result = answer_question(db, user.id, body.question, ids)
    except (ProcessingError, LLMError) as e:
        raise _unavailable(e)  # 실패한 턴은 저장하지 않는다 (재시도 가능)

    if session is None:
        session = ChatSession(user_id=user.id, title=_title(body.question))
        db.add(session)
        db.flush()
    sources = [SourceOut(**vars(s)).model_dump(mode="json") for s in result.sources]
    # 같은 트랜잭션의 now() 는 동일하므로, 순서가 보장되도록 시각을 명시한다
    now = datetime.now(timezone.utc)
    db.add_all(
        [
            ChatMessage(session_id=session.id, role="user", content=body.question, sources=[], created_at=now),
            ChatMessage(
                session_id=session.id,
                role="assistant",
                content=result.answer,
                status=result.status,
                sources=sources,
                created_at=now + timedelta(milliseconds=1),
            ),
        ]
    )
    db.commit()
    return ChatResponse(
        session_id=session.id,
        status=result.status,
        answer=result.answer,
        sources=[SourceOut(**vars(s)) for s in result.sources],
        top_score=result.top_score,
    )


# ---------- 대화 기록 ----------


@router.get("/sessions", response_model=list[SessionOut])
def list_sessions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    last = func.coalesce(func.max(ChatMessage.created_at), ChatSession.created_at)
    rows = db.execute(
        select(ChatSession, last.label("last_message_at"))
        .outerjoin(ChatMessage, ChatMessage.session_id == ChatSession.id)
        .where(ChatSession.user_id == user.id)
        .group_by(ChatSession.id)
        .order_by(last.desc())
    ).all()
    return [
        SessionOut(id=s.id, title=s.title, created_at=s.created_at, last_message_at=at) for s, at in rows
    ]


@router.get("/sessions/{session_id}", response_model=SessionDetail)
def get_session(
    session_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    s = _owned_session(db, user.id, session_id)
    msgs = db.scalars(
        select(ChatMessage).where(ChatMessage.session_id == s.id).order_by(ChatMessage.created_at, ChatMessage.role.desc())
    ).all()
    return SessionDetail(id=s.id, title=s.title, messages=[MessageOut.model_validate(m) for m in msgs])


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(
    session_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    s = _owned_session(db, user.id, session_id)
    db.delete(s)  # 메시지는 ON DELETE CASCADE
    db.commit()
