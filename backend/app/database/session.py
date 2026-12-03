from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

# connect_timeout: DB 에 접속조차 못 하는 상황(꺼짐/막힘)에서 서버 시작이 소리 없이 멈추지 않고 몇 초 안에 오류를 내게 한다
engine = create_engine(settings.database_url, pool_pre_ping=True, connect_args={"connect_timeout": 10})
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# (테이블, 컬럼, 타입) — create_all 이후에 추가된 컬럼. 새 DB 에서는 이미 있으므로 건너뛴다.
_ADDED_COLUMNS = [
    ("users", "recovery_code_hash", "VARCHAR(64)"),
    ("users", "token_version", "INTEGER NOT NULL DEFAULT 0"),
    ("chat_messages", "status", "VARCHAR(20)"),
    ("documents", "summary", "TEXT"),
    ("documents", "summary_status", "VARCHAR(20)"),
    ("documents", "summary_error", "TEXT"),
    ("quizzes", "status", "VARCHAR(20) NOT NULL DEFAULT 'completed'"),
    ("quizzes", "error", "TEXT"),
    ("questions", "position", "INTEGER NOT NULL DEFAULT 0"),
    ("quiz_attempt_sets", "kind", "VARCHAR(10) NOT NULL DEFAULT 'full'"),
]


LOCK_TIMEOUT_MESSAGE = (
    "DB 잠금 대기 시간이 초과되었습니다. 이전에 켜 둔 백엔드(uvicorn) 창이 남아 있는지 확인하고 "
    "모두 종료한 뒤 다시 시작하세요. (그래도 안 되면 DB 컨테이너를 재시작: docker compose restart db)"
)


def _lock_timeout_sql() -> str:
    return f"SET LOCAL lock_timeout = '{int(settings.db_lock_timeout_seconds)}s'"


def init_db() -> None:
    """pgvector 확장 활성화 후 테이블 생성. (MVP 단계: Alembic 대신 create_all)

    다른 연결(멈춘 이전 서버 등)이 테이블을 붙잡고 있어도 시작이 무한정 멈추지 않도록
    잠금 대기 시간을 제한하고, 이미 적용된 변경은 잠금 없이 건너뛴다.
    """
    from sqlalchemy import inspect, text
    from sqlalchemy.exc import OperationalError

    import app.models  # noqa: F401  모델 등록

    try:
        with engine.begin() as conn:
            conn.execute(text(_lock_timeout_sql()))
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        Base.metadata.create_all(engine)

        # 이미 만들어진 DB 를 위한 간단 마이그레이션 (Alembic 도입 전까지).
        # 컬럼이 이미 있으면 ALTER 를 실행하지 않는다 (ALTER 는 IF NOT EXISTS 여도 테이블 전체 잠금을 먼저 요구함)
        insp = inspect(engine)
        for table, column, ddl in _ADDED_COLUMNS:
            if column not in {c["name"] for c in insp.get_columns(table)}:
                with engine.begin() as conn:
                    conn.execute(text(_lock_timeout_sql()))
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
    except OperationalError as e:
        if "lock timeout" in str(e).lower():
            raise RuntimeError(LOCK_TIMEOUT_MESSAGE) from e
        raise


def limit_lock_wait(db) -> None:
    """현재 트랜잭션의 잠금 대기 시간을 제한한다 (시작 시 정리 작업이 다른 연결에 막혀 무한히 기다리지 않게)."""
    from sqlalchemy import text

    db.execute(text(_lock_timeout_sql()))


def raise_if_lock_timeout(e: Exception) -> None:
    if "lock timeout" in str(e).lower():
        raise RuntimeError(LOCK_TIMEOUT_MESSAGE) from e
