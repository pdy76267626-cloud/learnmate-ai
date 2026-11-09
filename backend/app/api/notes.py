import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.database.session import get_db
from app.models import StudyNote, User
from app.schemas.notes import NoteCreate, NoteOut, NoteUpdate
from app.services.document_service import get_owned_document

router = APIRouter(prefix="/notes", tags=["notes"])


def _owned_note(db: Session, user_id: uuid.UUID, note_id: uuid.UUID) -> StudyNote:
    """남의 노트는 존재 여부도 숨기고 404."""
    n = db.scalar(select(StudyNote).where(StudyNote.id == note_id, StudyNote.user_id == user_id))
    if n is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "노트를 찾을 수 없습니다.")
    return n


@router.get("", response_model=list[NoteOut])
def list_notes(
    document_id: uuid.UUID | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = select(StudyNote).where(StudyNote.user_id == user.id).order_by(StudyNote.updated_at.desc())
    if document_id:
        q = q.where(StudyNote.document_id == document_id)
    return db.scalars(q).all()


@router.post("", response_model=NoteOut, status_code=status.HTTP_201_CREATED)
def create_note(body: NoteCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if body.document_id:
        get_owned_document(db, user.id, body.document_id)  # 남의 문서에 노트를 붙일 수 없다
    count = db.scalar(select(func.count()).select_from(StudyNote).where(StudyNote.user_id == user.id))
    if (count or 0) >= settings.max_notes_per_user:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"노트는 최대 {settings.max_notes_per_user}개까지 저장할 수 있습니다."
        )
    note = StudyNote(
        user_id=user.id,
        document_id=body.document_id,
        title=body.title,
        content=body.content,
        note_type=body.note_type,
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    return note


@router.patch("/{note_id}", response_model=NoteOut)
def update_note(
    note_id: uuid.UUID,
    body: NoteUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    note = _owned_note(db, user.id, note_id)
    if body.title is not None:
        note.title = body.title
    if body.content is not None:
        note.content = body.content
    db.commit()
    db.refresh(note)
    return note


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(note_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(_owned_note(db, user.id, note_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
