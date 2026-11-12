from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models import User
from app.schemas.analytics import AdviceOut, StatsOut
from app.services.advice import generate_advice, get_advice
from app.services.analytics import compute_stats

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/stats", response_model=StatsOut)
def stats(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return compute_stats(db, user.id)


@router.get("/advice", response_model=AdviceOut | None)
def saved_advice(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """마지막으로 만든 AI 조언(없으면 null). AI를 부르지 않는다."""
    return get_advice(db, user.id)


@router.post("/advice", response_model=AdviceOut)
def make_advice(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """통계를 바탕으로 AI 조언을 만든다. 새로 푼 문제가 없으면 저장된 조언을 그대로 돌려준다."""
    return generate_advice(db, user.id)
