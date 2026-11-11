from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import ai, auth, documents, notes, quizzes
from app.database.session import init_db
from app.services.indexing import fail_interrupted_documents
from app.services.quiz_service import fail_interrupted_quizzes
from app.services.summarizer import fail_interrupted_summaries


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    fail_interrupted_documents()
    fail_interrupted_summaries()
    fail_interrupted_quizzes()
    yield


app = FastAPI(title="LearnMate AI", lifespan=lifespan)

# 프론트(Next.js)가 /api/* 를 이 서버로 프록시하므로 같은 출처로 동작 -> CORS 불필요
app.include_router(auth.router, prefix="/api/v1")
app.include_router(documents.router, prefix="/api/v1")
app.include_router(ai.router, prefix="/api/v1")
app.include_router(notes.router, prefix="/api/v1")
app.include_router(quizzes.router, prefix="/api/v1")


@app.get("/api/v1/health")
def health():
    return {"status": "ok"}
