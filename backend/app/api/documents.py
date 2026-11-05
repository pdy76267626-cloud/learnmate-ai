import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models import Document, User
from app.schemas.documents import SUBJECTS, DocumentOut, DocumentStatusOut
from app.services import document_service as svc
from app.services.indexing import process_document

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


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(
    document_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    return svc.get_owned_document(db, user.id, document_id)


@router.get("/{document_id}/status", response_model=DocumentStatusOut)
def get_status(
    document_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    return svc.get_owned_document(db, user.id, document_id)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    doc = svc.get_owned_document(db, user.id, document_id)
    path = doc.file_path
    db.delete(doc)  # document_chunks 는 ON DELETE CASCADE 로 함께 삭제
    db.commit()
    svc.remove_file(path)
