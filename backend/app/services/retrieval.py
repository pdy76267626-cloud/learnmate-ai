"""사용자 범위 벡터 검색. 모든 검색은 user_id 로 제한된다."""

import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Document, DocumentChunk


@dataclass
class Hit:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    title: str
    page: int | None
    content: str
    score: float  # 코사인 유사도 (1에 가까울수록 유사)


def completed_document_count(db: Session, user_id: uuid.UUID) -> int:
    return len(
        db.scalars(
            select(Document.id).where(Document.user_id == user_id, Document.status == "completed")
        ).all()
    )


def search_chunks(
    db: Session,
    user_id: uuid.UUID,
    query_vector: list[float],
    *,
    k: int | None = None,
    document_ids: list[uuid.UUID] | None = None,
) -> list[Hit]:
    """user_id 조건은 청크와 문서 양쪽에 모두 건다(이중 방어). 처리 완료된 문서만 대상."""
    k = k or settings.search_top_k
    distance = DocumentChunk.embedding.cosine_distance(query_vector)
    q = (
        select(DocumentChunk, Document.title, distance.label("distance"))
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(
            DocumentChunk.user_id == user_id,
            Document.user_id == user_id,
            Document.status == "completed",
        )
        .order_by(distance)
        .limit(k)
    )
    if document_ids:
        q = q.where(DocumentChunk.document_id.in_(document_ids))
    # NOTE: 데이터가 매우 많아지면 HNSW + 필터 조합에서 결과가 k개보다 적게 나올 수 있다
    # (pgvector 0.8+ 의 hnsw.iterative_scan 으로 완화). 현재 규모에서는 문제 없음.
    return [
        Hit(
            chunk_id=c.id,
            document_id=c.document_id,
            title=title,
            page=c.page,
            content=c.content,
            score=round(1.0 - float(dist), 4),
        )
        for c, title, dist in db.execute(q).all()
    ]
