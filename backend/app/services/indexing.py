"""업로드된 문서를 추출 → 청킹 → 임베딩 → pgvector 저장하고 상태를 갱신한다. (백그라운드 실행)"""

import logging
import uuid

from app.core.config import settings
from app.database.session import SessionLocal, limit_lock_wait
from app.models import Document, DocumentChunk
from app.services import embeddings
from app.services.chunking import chunk_pages
from app.services.document_service import remove_file
from app.services.extraction import ProcessingError, RetryableError, extract_pages

log = logging.getLogger(__name__)


def process_document(document_id: uuid.UUID) -> None:
    """원본은 성공하거나 '다시 해도 소용없는 실패'일 때 지운다. 한도·일시 오류처럼 재시도할 수 있는 실패는
    재시도 버튼으로 다시 처리할 수 있도록 남겨 둔다(문서를 삭제하면 함께 삭제)."""
    keep_file = False
    with SessionLocal() as db:
        doc = db.get(Document, document_id)
        if doc is None:  # 처리 전에 삭제됨
            return
        path, file_type, user_id = doc.file_path, doc.file_type, doc.user_id
        try:
            pages = extract_pages(path, file_type)
            chunks = chunk_pages(pages, settings.chunk_size, settings.chunk_overlap)
            if not chunks:
                raise ProcessingError("문서에서 처리할 수 있는 내용을 찾지 못했습니다.")
            if len(chunks) > settings.max_chunks_per_doc:
                raise ProcessingError(
                    f"문서가 너무 깁니다. (분량 {len(chunks)}조각 > 한도 {settings.max_chunks_per_doc}조각) "
                    "나눠서 올려주세요."
                )
            vectors = embeddings.get_embedder().embed_documents([c.text for c in chunks])
            if len(vectors) != len(chunks):
                raise RuntimeError("embedding count mismatch")

            db.add_all(
                DocumentChunk(
                    user_id=user_id,
                    document_id=document_id,
                    chunk_index=c.index,
                    page=c.page,
                    content=c.text,
                    embedding=v,
                )
                for c, v in zip(chunks, vectors)
            )
            doc.status, doc.chunk_count, doc.error_message = "completed", len(chunks), None
            db.commit()
        except RetryableError as e:
            db.rollback()
            keep_file = _mark_failed(db, document_id, str(e))
        except ProcessingError as e:
            db.rollback()
            _mark_failed(db, document_id, str(e))
        except Exception:
            # 예기치 못한 오류(일시적 AI/DB 오류, 처리 중 삭제 등): 내부 정보는 로그에만 남기고 재시도 가능하게 둔다
            log.exception("document processing failed: %s", document_id)
            db.rollback()
            keep_file = _mark_failed(db, document_id, "문서 처리 중 오류가 발생했습니다. 다시 시도해 주세요.")
        finally:
            if not keep_file:
                remove_file(path)  # 개인 자료는 필요한 동안만 보관한다


def _mark_failed(db, document_id: uuid.UUID, message: str) -> bool:
    """실패로 표시한다. 문서가 아직 있으면 True(원본을 보관해도 됨), 이미 삭제됐으면 False."""
    doc = db.get(Document, document_id)
    if doc is None:
        return False
    doc.status, doc.error_message, doc.chunk_count = "failed", message, 0
    db.commit()
    return True


def fail_interrupted_documents() -> int:
    """서버 재시작 등으로 백그라운드 작업이 사라진 'processing' 문서를 실패 처리."""
    with SessionLocal() as db:
        limit_lock_wait(db)
        stuck = db.query(Document).filter(Document.status == "processing").all()
        for d in stuck:
            d.status = "failed"
            d.error_message = "서버가 재시작되어 처리가 중단되었습니다. '다시 시도'를 눌러 주세요."
        db.commit()
        return len(stuck)
