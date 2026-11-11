"""업로드된 문서를 추출 → 청킹 → 임베딩 → pgvector 저장하고 상태를 갱신한다. (백그라운드 실행)"""

import logging
import uuid

from app.core.config import settings
from app.database.session import SessionLocal, limit_lock_wait
from app.models import Document, DocumentChunk
from app.services import embeddings
from app.services.chunking import chunk_pages
from app.services.document_service import remove_file
from app.services.extraction import ProcessingError, extract_pages

log = logging.getLogger(__name__)


def process_document(document_id: uuid.UUID) -> None:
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
        except ProcessingError as e:
            db.rollback()
            _mark_failed(db, document_id, str(e))
        except Exception:
            # 처리 중 삭제(FK 위반) 등 예기치 못한 오류: 내부 정보는 로그에만 남긴다
            log.exception("document processing failed: %s", document_id)
            db.rollback()
            _mark_failed(db, document_id, "문서 처리 중 오류가 발생했습니다. 다시 시도해 주세요.")
        finally:
            remove_file(path)  # 원본은 보관하지 않는다 (휘발성 디스크 + 개인 자료 최소 보관)


def _mark_failed(db, document_id: uuid.UUID, message: str) -> None:
    doc = db.get(Document, document_id)
    if doc is not None:
        doc.status, doc.error_message, doc.chunk_count = "failed", message, 0
        db.commit()


def fail_interrupted_documents() -> int:
    """서버 재시작 등으로 백그라운드 작업이 사라진 'processing' 문서를 실패 처리."""
    with SessionLocal() as db:
        limit_lock_wait(db)
        stuck = db.query(Document).filter(Document.status == "processing").all()
        for d in stuck:
            d.status = "failed"
            d.error_message = "서버가 재시작되어 처리가 중단되었습니다. 다시 업로드해 주세요."
            remove_file(d.file_path)
        db.commit()
        return len(stuck)
