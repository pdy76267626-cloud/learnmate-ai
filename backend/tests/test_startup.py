import time

import pytest
from sqlalchemy import inspect, text

from app.core.config import settings
from app.database.session import engine, init_db


@pytest.fixture()
def holder():
    """다른 연결이 chat_messages 를 읽는 트랜잭션을 열어둔 상태(멈춘 이전 서버 흉내)."""
    conn = engine.connect()
    conn.execute(text("SELECT 1 FROM chat_messages LIMIT 1"))
    try:
        yield conn
    finally:
        conn.rollback()
        conn.close()


def test_startup_does_not_hang_when_schema_is_current(holder):
    t = time.monotonic()
    init_db()  # 컬럼이 이미 있으면 ALTER 를 하지 않으므로 잠금과 무관하게 즉시 끝나야 한다
    assert time.monotonic() - t < 3


def test_startup_fails_fast_with_clear_message_when_migration_is_blocked(monkeypatch):
    monkeypatch.setattr(settings, "db_lock_timeout_seconds", 1)
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE chat_messages DROP COLUMN status"))
    holder = engine.connect()
    holder.execute(text("SELECT 1 FROM chat_messages LIMIT 1"))
    try:
        t = time.monotonic()
        with pytest.raises(RuntimeError, match="잠금"):
            init_db()
        assert time.monotonic() - t < 5  # 무한 대기가 아니라 제한 시간 내 실패
    finally:
        holder.rollback()
        holder.close()
    init_db()  # 잠금이 풀리면 정상 적용
    assert "status" in {c["name"] for c in inspect(engine).get_columns("chat_messages")}


def test_migration_adds_missing_column_when_not_blocked():
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE chat_messages DROP COLUMN status"))
    init_db()
    assert "status" in {c["name"] for c in inspect(engine).get_columns("chat_messages")}
