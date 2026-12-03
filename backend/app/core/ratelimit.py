"""사용자별 분당 호출 제한 (프로세스 메모리). 무료 AI 호출량 보호용 — 단일 인스턴스 가정."""

import time
import uuid
from collections import defaultdict, deque

from fastapi import HTTPException, status

from app.core.config import settings

_calls: dict[tuple[str, uuid.UUID], deque[float]] = defaultdict(deque)


def _check(bucket: str, user_id: uuid.UUID, limit: int, message: str, now: float | None) -> None:
    now = time.monotonic() if now is None else now
    q = _calls[(bucket, user_id)]
    while q and now - q[0] >= 60:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, message)
    q.append(now)


def check_ai_rate_limit(user_id: uuid.UUID, now: float | None = None) -> None:
    """질문·검색·요약·문제 생성·학습 조언이 함께 쓰는 사용자별 분당 호출 제한."""
    _check("ai", user_id, settings.chat_rate_per_minute, "질문이 너무 빠르게 이어지고 있습니다. 잠시 후 다시 시도해 주세요.", now)


def check_upload_rate_limit(user_id: uuid.UUID, now: float | None = None) -> None:
    """업로드는 임베딩 호출을 만들기 때문에 별도(더 낮은) 한도를 둔다. 질문 한도와 서로 영향을 주지 않는다."""
    _check("upload", user_id, settings.upload_rate_per_minute, "업로드가 너무 빠르게 이어지고 있습니다. 잠시 후 다시 시도해 주세요.", now)


def reset() -> None:
    _calls.clear()
    _keyed.clear()


_keyed: dict[tuple[str, str], deque[float]] = defaultdict(deque)


def check_keyed_limit(bucket: str, key: str, limit: int, window_seconds: int, message: str, now: float | None = None) -> None:
    """임의의 키(예: 이메일)별 호출 제한. 비밀번호 찾기처럼 로그인 전 요청을 막는 데 쓴다."""
    now = time.monotonic() if now is None else now
    q = _keyed[(bucket, key)]
    while q and now - q[0] >= window_seconds:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, message)
    q.append(now)
