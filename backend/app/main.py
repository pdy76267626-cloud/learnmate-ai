from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import DEV_JWT_SECRET, settings
from app.api import ai, analytics, auth, documents, notes, quizzes, wrong_notes
from sqlalchemy.exc import OperationalError

from app.database.session import init_db, raise_if_lock_timeout
from app.services.indexing import fail_interrupted_documents
from app.services.quiz_service import fail_interrupted_quizzes
from app.services.summarizer import fail_interrupted_summaries


def run_startup_cleanup() -> None:
    """재시작으로 끊긴 작업을 실패 처리. 다른 연결이 행을 잡고 있으면 무한 대기 대신 명확한 오류로 끝낸다."""
    try:
        fail_interrupted_documents()
        fail_interrupted_summaries()
        fail_interrupted_quizzes()
    except OperationalError as e:
        raise_if_lock_timeout(e)
        raise


def check_production_settings() -> None:
    """HTTPS(배포) 설정인데 기본 JWT 비밀키 그대로면 누구나 로그인 쿠키를 위조할 수 있으므로 시작을 막는다."""
    if settings.cookie_secure and settings.jwt_secret == DEV_JWT_SECRET:
        raise RuntimeError("JWT_SECRET 이 기본값입니다. 배포 환경에서는 긴 무작위 문자열로 바꿔 주세요.")


@asynccontextmanager
async def lifespan(_: FastAPI):
    check_production_settings()
    init_db()
    run_startup_cleanup()
    yield


app = FastAPI(title="LearnMate AI", lifespan=lifespan)

# 프론트(Next.js)가 /api/* 를 이 서버로 프록시하므로 같은 출처로 동작 -> CORS 불필요
app.include_router(auth.router, prefix="/api/v1")
app.include_router(documents.router, prefix="/api/v1")
app.include_router(ai.router, prefix="/api/v1")
app.include_router(notes.router, prefix="/api/v1")
app.include_router(quizzes.router, prefix="/api/v1")
app.include_router(wrong_notes.router, prefix="/api/v1")
app.include_router(analytics.router, prefix="/api/v1")


@app.get("/api/v1/health")
def health():
    return {"status": "ok"}


@app.get("/api/v1/health/db")
def health_db():
    """DB까지 한 번 건드린다. 외부 핑(keep-alive)이 서버와 DB를 함께 깨어 있게 하는 용도."""
    from sqlalchemy import text

    from app.database.session import engine

    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok", "db": "ok"}
