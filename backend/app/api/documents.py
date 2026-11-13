import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models import Document, User
from app.core.config import settings
from app.core.ratelimit import check_ai_rate_limit, check_upload_rate_limit
from app.schemas.documents import SUBJECTS, DocumentDetailOut, DocumentOut, DocumentStatusOut
from app.services import document_service as svc
from app.services.indexing import process_document
from app.services.summarizer import generate_summary

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("/upload", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    subject: str = Form("기타"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if subject not in SUBJECTS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "허용되지 않는 과목입니다.")
    owned = db.scalar(select(func.count()).select_from(Document).where(Document.user_id == user.id))
    if (owned or 0) >= settings.max_documents_per_user:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"자료는 최대 {settings.max_documents_per_user}개까지 올릴 수 있습니다. 안 쓰는 자료를 삭제해 주세요.",
        )
    check_upload_rate_limit(user.id)
    path, ext = await svc.save_upload(file, user.id)
    doc = Document(
        user_id=user.id,
        title=svc._clean_title(file.filename),
        file_path=str(path),
        file_type=ext,
        subject=subject,
        status="processing",
    )
    db.add(doc)
    db.commit()
    background_tasks.add_task(process_document, doc.id)
    return doc


@router.get("", response_model=list[DocumentOut])
def list_documents(
    subject: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = select(Document).where(Document.user_id == user.id).order_by(Document.created_at.desc())
    if subject:
        q = q.where(Document.subject == subject)
    return db.scalars(q).all()


@router.get("/{document_id}", response_model=DocumentDetailOut)
def get_document(
    document_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    return svc.get_owned_document(db, user.id, document_id)


@router.get("/{document_id}/status", response_model=DocumentStatusOut)
def get_status(
    document_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    return svc.get_owned_document(db, user.id, document_id)


@router.post("/{document_id}/retry", response_model=DocumentOut, status_code=status.HTTP_202_ACCEPTED)
def retry_document(
    document_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """AI 한도·일시 오류 등으로 실패한 자료를 다시 올리지 않고 같은 원본으로 다시 처리한다."""
    doc = svc.get_owned_document(db, user.id, document_id)
    if doc.status == "processing":  # 이미 진행 중이면 중복 작업 없이 현재 상태를 돌려준다
        return doc
    if not doc.can_retry:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "다시 처리할 수 없는 자료입니다. 삭제 후 다시 업로드해 주세요.",
        )
    check_upload_rate_limit(user.id)  # 임베딩 호출이 다시 생기므로 업로드와 같은 한도
    doc.status, doc.error_message = "processing", None
    db.commit()
    background_tasks.add_task(process_document, doc.id)
    return doc


@router.post(
    "/{document_id}/summary", response_model=DocumentDetailOut, status_code=status.HTTP_202_ACCEPTED
)
def request_summary(
    document_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """요약·핵심 개념 생성을 백그라운드로 시작한다. 진행 상태는 GET /documents/{id} 의 summary_status 로 확인."""
    doc = svc.get_owned_document(db, user.id, document_id)
    if doc.status != "completed":
        raise HTTPException(status.HTTP_409_CONFLICT, "처리가 완료된 문서만 요약할 수 있습니다.")
    if doc.summary_status == "processing":  # 이미 진행 중이면 중복 호출 없이 현재 상태를 돌려준다
        return doc
    check_ai_rate_limit(user.id)
    doc.summary_status, doc.summary_error = "processing", None
    db.commit()
    background_tasks.add_task(generate_summary, doc.id)
    return doc


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    doc = svc.get_owned_document(db, user.id, document_id)
    path = doc.file_path
    db.delete(doc)  # document_chunks 는 ON DELETE CASCADE 로 함께 삭제
    db.commit()
    svc.remove_file(path)
