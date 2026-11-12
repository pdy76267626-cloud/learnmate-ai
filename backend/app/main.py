from contextlib import asynccontextmanager

from fastapi import FastAPI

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


@asynccontextmanager
async def lifespan(_: FastAPI):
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
