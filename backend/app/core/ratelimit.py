"""사용자별 분당 호출 제한 (프로세스 메모리). 무료 AI 호출량 보호용 — 단일 인스턴스 가정."""

import time
import uuid
from collections import defaultdict, deque

from fastapi import HTTPException, status

from app.core.config import settings

_calls: dict[uuid.UUID, deque[float]] = defaultdict(deque)


def check_ai_rate_limit(user_id: uuid.UUID, now: float | None = None) -> None:
    now = time.monotonic() if now is None else now
    q = _calls[user_id]
    while q and now - q[0] >= 60:
        q.popleft()
    if len(q) >= settings.chat_rate_per_minute:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "질문이 너무 빠르게 이어지고 있습니다. 잠시 후 다시 시도해 주세요.",
        )
    q.append(now)


def reset() -> None:
    _calls.clear()
