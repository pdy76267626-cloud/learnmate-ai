import os
import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import settings
from app.database.session import Base


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


def _created() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = _uuid_pk()
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    nickname: Mapped[str] = mapped_column(String(50))
    created_at: Mapped[datetime] = _created()
    # 복구 코드는 원문을 저장하지 않고 SHA-256 해시만 저장한다 (가입 때 한 번만 보여 줌)
    recovery_code_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # 비밀번호를 바꾸면 +1 → 이전에 발급된 로그인 쿠키가 모두 무효가 된다
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")


class PasswordResetToken(Base):
    """이메일로 보낸 재설정 링크. 토큰 원문은 저장하지 않고 해시만 저장한다 (30분 유효, 1회용)."""

    __tablename__ = "password_reset_tokens"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = _created()


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(255))
    file_path: Mapped[str] = mapped_column(String(500))
    file_type: Mapped[str] = mapped_column(String(10))  # pdf | txt
    subject: Mapped[str] = mapped_column(String(50))
    status: Mapped[str] = mapped_column(String(20), default="processing")  # processing|completed|failed
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    # 요약 단계에서 추출한 핵심 개념 목록 -> 문제의 concept 값을 이 목록에서만 고르게 해 통계 오염 방지
    concepts: Mapped[list] = mapped_column(JSONB, default=list)
    # AI 요약 (백그라운드 생성): summary_status = None(안 만듦) | processing | completed | failed
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    summary_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = _created()

    chunks: Mapped[list["DocumentChunk"]] = relationship(
        back_populates="document", cascade="all, delete-orphan", passive_deletes=True
    )

    @property
    def can_retry(self) -> bool:
        """실패했고 원본이 아직 남아 있으면 '다시 시도'로 같은 파일을 다시 처리할 수 있다."""
        return self.status == "failed" and bool(self.file_path) and os.path.exists(self.file_path)


class DocumentChunk(Base):
    """Chroma 대체: 청크와 임베딩을 PostgreSQL(pgvector)에 저장. 검색 시 user_id 필터 필수."""

    __tablename__ = "document_chunks"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    chunk_index: Mapped[int] = mapped_column(Integer)
    page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    content: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(settings.embedding_dim))

    document: Mapped[Document] = relationship(back_populates="chunks")

    __table_args__ = (
        Index(
            "ix_document_chunks_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = _created()

    messages: Mapped[list["ChatMessage"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", passive_deletes=True
    )


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[uuid.UUID] = _uuid_pk()
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("chat_sessions.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(10))  # user | assistant
    content: Mapped[str] = mapped_column(Text)
    sources: Mapped[list] = mapped_column(JSONB, default=list)  # 검색 메타데이터 기반 출처 스냅샷
    status: Mapped[str | None] = mapped_column(String(20), nullable=True)  # assistant: answered|no_evidence|no_documents
    created_at: Mapped[datetime] = _created()

    session: Mapped[ChatSession] = relationship(back_populates="messages")


class Quiz(Base):
    __tablename__ = "quizzes"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(255))
    difficulty: Mapped[str] = mapped_column(String(20), default="medium")
    question_count: Mapped[int] = mapped_column(Integer, default=0)
    # 백그라운드 생성 상태: generating | completed | failed
    status: Mapped[str] = mapped_column(String(20), default="generating")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = _created()

    questions: Mapped[list["Question"]] = relationship(
        back_populates="quiz", cascade="all, delete-orphan", passive_deletes=True
    )


class Question(Base):
    __tablename__ = "questions"

    id: Mapped[uuid.UUID] = _uuid_pk()
    quiz_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("quizzes.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int] = mapped_column(Integer, default=0)  # 퀴즈 안에서의 순서
    question_text: Mapped[str] = mapped_column(Text)
    options: Mapped[list] = mapped_column(JSONB)  # 4지선다
    correct_answer: Mapped[int] = mapped_column(Integer)  # 0~3, 클라이언트에 노출 금지
    explanation: Mapped[str] = mapped_column(Text)
    concept: Mapped[str] = mapped_column(String(100), index=True)  # documents.concepts 중에서만 선택
    # 생성 근거 추적(검토용)
    source_chunk_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("document_chunks.id", ondelete="SET NULL"), nullable=True
    )

    quiz: Mapped[Quiz] = relationship(back_populates="questions")


class QuizAttemptSet(Base):
    """퀴즈 1회 풀이 단위. 세트 점수와 재풀이를 구분하기 위함."""

    __tablename__ = "quiz_attempt_sets"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    quiz_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("quizzes.id", ondelete="CASCADE"), index=True
    )
    score: Mapped[int] = mapped_column(Integer, default=0)
    total: Mapped[int] = mapped_column(Integer, default=0)
    # full = 퀴즈 전체 풀이, retry = 오답 노트에서 틀린 문제만 다시 푼 기록 (퀴즈 풀이 기록 목록에는 full 만 보인다)
    kind: Mapped[str] = mapped_column(String(10), default="full", server_default="full")
    submitted_at: Mapped[datetime] = _created()


class QuizAttempt(Base):
    __tablename__ = "quiz_attempts"

    id: Mapped[uuid.UUID] = _uuid_pk()
    attempt_set_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("quiz_attempt_sets.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), index=True
    )
    selected_answer: Mapped[int] = mapped_column(Integer)
    is_correct: Mapped[bool] = mapped_column(Boolean)
    attempted_at: Mapped[datetime] = _created()

    __table_args__ = (UniqueConstraint("attempt_set_id", "question_id"),)


class StudyNote(Base):
    __tablename__ = "study_notes"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(255))
    content: Mapped[str] = mapped_column(Text)
    note_type: Mapped[str] = mapped_column(String(20), default="summary")
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class StudyAdvice(Base):
    """사용자별 마지막 AI 학습 조언 1건. 풀이 수가 그대로면 다시 만들지 않아 무료 호출량을 아낀다."""

    __tablename__ = "study_advice"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True
    )
    content: Mapped[dict] = mapped_column(JSONB)  # {summary, weak_points[{concept, advice}], next_steps[]}
    answers_at_generation: Mapped[int] = mapped_column(Integer)  # 만들 때까지 푼 문제 수
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
