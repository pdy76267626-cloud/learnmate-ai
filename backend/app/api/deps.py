from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import decode_access_payload
from app.database.session import get_db
from app.models import User


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    """쿠키의 JWT로 사용자 식별. 모든 보호 API는 이 의존성을 통해 user_id를 얻는다."""
    token = request.cookies.get(settings.cookie_name)
    decoded = decode_access_payload(token) if token else None
    user = db.get(User, decoded[0]) if decoded else None
    # 비밀번호를 바꾸면 token_version 이 올라가서, 이전에 발급된 쿠키는 여기서 걸러진다
    if user is None or (user.token_version or 0) != decoded[1]:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "인증이 필요합니다.")
    return user
