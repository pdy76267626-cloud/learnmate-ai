import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models import User
from app.schemas.wrong_notes import RetryResult, RetrySubmit, Status, WrongNoteList
from app.services.wrong_notes import list_wrong_notes, retry_wrong_notes

router = APIRouter(prefix="/wrong-notes", tags=["wrong-notes"])


@router.get("", response_model=WrongNoteList)
def get_wrong_notes(
    state: Status = "open",
    concept: str | None = Query(default=None, max_length=100),
    document_id: uuid.UUID | None = None,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return list_wrong_notes(db, user.id, state=state, concept=concept, document_id=document_id, limit=limit, offset=offset)


@router.post("/retry", response_model=RetryResult)
def retry(body: RetrySubmit, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """틀린 문제만 다시 풀고 서버에서 채점한다. 맞히면 '해결됨'으로 옮겨진다."""
    return retry_wrong_notes(db, user.id, body.answers)
