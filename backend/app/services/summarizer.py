"""문서 요약(map-reduce)과 핵심 개념 추출. 백그라운드에서 실행되며 결과를 documents 에 저장한다."""

import logging
import math
import re
import uuid

from sqlalchemy import select

from app.core.config import settings
from app.database.session import SessionLocal, limit_lock_wait
from app.models import Document, DocumentChunk
from app.services import llm as llm_mod
from app.services.llm import LLM, LLMError, build_summary_content

log = logging.getLogger(__name__)

MAX_CONCEPTS = 10
CONCEPT_MAX_LEN = 30
SUMMARY_MAX_CHARS = 8000


def make_batches(texts: list[str]) -> list[str]:
    """조각을 순서대로 묶어 map 단계 입력으로 만든다. 호출 수는 summary_max_map_calls 이하로 제한."""
    total = sum(len(t) for t in texts)
    limit = max(1, settings.summary_max_map_calls)
    size = max(settings.summary_batch_chars, math.ceil(total / limit))
    batches, cur, cur_len = [], [], 0
    for t in texts:
        if cur and cur_len + len(t) > size:
            batches.append("\n\n".join(cur))
            cur, cur_len = [], 0
        cur.append(t)
        cur_len += len(t) + 2
    if cur:
        batches.append("\n\n".join(cur))
    if len(batches) > limit:  # 조각 경계 때문에 한도를 넘으면 조각 수 기준으로 균등 분할해 호출 수를 보장
        n = len(texts)
        batches = ["\n\n".join(texts[i * n // limit : (i + 1) * n // limit]) for i in range(limit)]
    return batches


def clean_concepts(raw: list[str]) -> list[str]:
    """모델이 준 개념을 정리: 서식 문자 제거, 빈 값/너무 긴 문장 제외, 대소문자 무시 중복 제거, 최대 10개."""
    out, seen = [], set()
    for c in raw:
        c = re.sub(r"[*#`_\[\]\"“”'‘’]", "", str(c)).strip(" \t\n-•·,.:;")
        c = re.sub(r"\s+", " ", c)
        key = c.casefold()
        if not c or len(c) > CONCEPT_MAX_LEN or key in seen:
            continue
        seen.add(key)
        out.append(c)
        if len(out) >= MAX_CONCEPTS:
            break
    return out


def summarize_document(llm: LLM, chunk_texts: list[str]) -> tuple[str, list[str]]:
    if not chunk_texts:
        raise LLMError("요약할 내용이 없습니다.")
    batches = make_batches(chunk_texts)
    if len(batches) == 1:
        res = llm.summarize(build_summary_content("document", batches), partial=False)
    else:
        parts = []
        for b in batches:  # map: 부분 요약
            p = llm.summarize(build_summary_content("document", [b]), partial=True)
            parts.append(p.summary.strip() + "\n(핵심 개념: " + ", ".join(clean_concepts(p.concepts)) + ")")
        # reduce: 부분 요약들을 합쳐 최종 요약
        res = llm.summarize(build_summary_content("parts", parts), partial=False)
    summary = res.summary.strip()
    if not summary:
        raise LLMError("AI가 빈 요약을 돌려주었습니다. 다시 시도해 주세요.")
    concepts = clean_concepts(res.concepts)
    if not concepts:
        raise LLMError("AI가 핵심 개념을 찾지 못했습니다. 다시 시도해 주세요.")
    return summary[:SUMMARY_MAX_CHARS], concepts


def generate_summary(document_id: uuid.UUID) -> None:
    """BackgroundTasks 에서 실행. 실패해도 이전 요약/개념은 지우지 않고 상태·사유만 남긴다."""
    with SessionLocal() as db:
        doc = db.get(Document, document_id)
        if doc is None:  # 요청 직후 삭제됨
            return
        try:
            texts = list(
                db.scalars(
                    select(DocumentChunk.content)
                    .where(DocumentChunk.document_id == document_id, DocumentChunk.user_id == doc.user_id)
                    .order_by(DocumentChunk.chunk_index)
                )
            )
            summary, concepts = summarize_document(llm_mod.get_llm(), texts)
            doc.summary, doc.concepts = summary, concepts
            doc.summary_status, doc.summary_error = "completed", None
        except LLMError as e:
            doc.summary_status, doc.summary_error = "failed", str(e)
        except Exception:
            log.exception("summary failed: %s", document_id)
            db.rollback()
            doc = db.get(Document, document_id)
            if doc is None:
                return
            doc.summary_status = "failed"
            doc.summary_error = "요약 중 오류가 발생했습니다. 다시 시도해 주세요."
        try:
            db.commit()
        except Exception:  # 처리 중 문서가 삭제된 경우 등
            log.exception("could not save summary: %s", document_id)
            db.rollback()


def fail_interrupted_summaries() -> int:
    """서버 재시작 등으로 사라진 'processing' 요약을 실패 처리."""
    with SessionLocal() as db:
        limit_lock_wait(db)
        stuck = db.scalars(select(Document).where(Document.summary_status == "processing")).all()
        for d in stuck:
            d.summary_status = "failed"
            d.summary_error = "서버가 재시작되어 요약이 중단되었습니다. 다시 시도해 주세요."
        db.commit()
        return len(stuck)
