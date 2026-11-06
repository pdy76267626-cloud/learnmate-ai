"""질문 → 검색 → 근거 판정 → 답변 생성 → 출처 확정."""

import uuid
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.core.config import settings
from app.services import embeddings, llm as llm_mod
from app.services.retrieval import Hit, completed_document_count, search_chunks

NO_DOCUMENTS_MSG = "아직 처리가 완료된 학습 자료가 없습니다. 먼저 '내 자료'에서 자료를 업로드해 주세요."
NO_EVIDENCE_MSG = (
    "업로드한 자료에서 이 질문에 대한 충분한 근거를 찾지 못했습니다. "
    "질문을 더 구체적으로 바꾸거나, 관련 자료를 추가로 업로드해 주세요."
)


@dataclass
class Source:
    document_id: uuid.UUID
    title: str
    page: int | None
    snippet: str
    score: float


@dataclass
class QAResult:
    status: str  # answered | no_evidence | no_documents
    answer: str
    sources: list[Source] = field(default_factory=list)
    top_score: float | None = None


def _snippet(text: str, n: int = 200) -> str:
    text = " ".join(text.split())
    return text if len(text) <= n else text[:n].rstrip() + "…"


def to_source(h: Hit) -> Source:
    return Source(h.document_id, h.title, h.page, _snippet(h.content), h.score)


def answer_question(
    db: Session,
    user_id: uuid.UUID,
    question: str,
    document_ids: list[uuid.UUID] | None = None,
) -> QAResult:
    if completed_document_count(db, user_id) == 0:
        return QAResult("no_documents", NO_DOCUMENTS_MSG)

    qvec = embeddings.get_embedder().embed_query(question)
    hits = search_chunks(db, user_id, qvec, document_ids=document_ids)
    top = hits[0].score if hits else None

    # 1차 판정: 검색 유사도. 부족하면 LLM을 호출하지 않는다(호출량 절약 + 환각 방지)
    relevant = [h for h in hits if h.score >= settings.relevance_threshold]
    if not relevant:
        return QAResult("no_evidence", NO_EVIDENCE_MSG, top_score=top)

    out = llm_mod.get_llm().answer(question, relevant)

    # 2차 판정: 모델이 답할 수 없다고 했거나, 근거 번호를 하나도 대지 못하면 답변을 신뢰하지 않는다.
    # 출처는 모델이 쓴 텍스트가 아니라, 우리가 검색한 청크 중 모델이 인용한 번호의 메타데이터로만 만든다.
    cited = [n for n in dict.fromkeys(out.used_sources) if 1 <= n <= len(relevant)]
    if not out.answerable or not out.answer.strip() or not cited:
        return QAResult("no_evidence", NO_EVIDENCE_MSG, top_score=top)

    return QAResult(
        "answered",
        out.answer.strip(),
        [to_source(relevant[n - 1]) for n in cited],
        top_score=top,
    )
