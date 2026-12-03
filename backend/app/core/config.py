import re

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_MODEL_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def normalize_database_url(v):
    """Supabase/Render 등은 postgres:// 또는 postgresql:// 로 주므로 psycopg3 드라이버 형식으로 맞춘다."""
    if not isinstance(v, str):
        return v
    url = v.strip().strip("\"'").strip()
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


DEV_JWT_SECRET = "dev-only-secret-change-me-0123456789abcdef"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator("database_url", mode="before")
    @classmethod
    def _normalize_database_url(cls, v):
        return normalize_database_url(v)

    @field_validator("chat_model", mode="before")
    @classmethod
    def _clean_chat_model(cls, v):
        if not isinstance(v, str):
            return v
        name = v.strip().strip("\"'").strip()
        if name.startswith("models/"):
            name = name[len("models/"):]
        if not _MODEL_NAME_RE.match(name):
            raise ValueError(
                f"CHAT_MODEL 값이 올바르지 않습니다: {v!r}. "
                "backend/.env 에 공백·따옴표·설명 없이 모델 이름만 적으세요. 예) CHAT_MODEL=gemini-flash-latest"
            )
        return name

    database_url: str = "postgresql+psycopg://learnmate:learnmate@localhost:5432/learnmate"
    jwt_secret: str = DEV_JWT_SECRET
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60 * 24  # 1일
    cookie_name: str = "access_token"
    cookie_secure: bool = False  # 배포(HTTPS)에서는 true

    # 비밀번호 재설정
    app_base_url: str = "http://localhost:3000"  # 재설정 링크에 들어갈 프론트 주소 (배포: https://<내 vercel 주소>)
    reset_token_minutes: int = 30
    # 메일 발송. 아래 둘 다 비어 있으면 메일을 보내지 않고 링크를 서버 로그에만 남긴다(개발용).
    # 1) brevo_api_key: HTTPS(443)로 보내는 방식. Render 무료 플랜은 SMTP 포트가 막혀 있어서 배포에서는 이 방식을 쓴다.
    brevo_api_key: str = ""
    # 2) smtp_*: 전통적인 SMTP. 내 컴퓨터나 SMTP 포트가 열린 서버에서 쓴다.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    mail_from: str = ""  # 예: LearnMate AI <no-reply@example.com>
    gemini_api_key: str = ""

    # 업로드 제한
    max_upload_mb: int = 20
    upload_dir: str = "storage/uploads"

    # 임베딩 (Gemini embedding 모델을 768차원으로 사용)
    embedding_dim: int = 768
    embedding_model: str = "gemini-embedding-001"
    embedding_batch_size: int = 50

    # 시작 시 DB 변경이 다른 연결 때문에 무한정 멈추지 않도록 잠금 대기 제한(초)
    db_lock_timeout_seconds: int = 10

    # 질문/답변 (RAG)
    # 모델명은 시간이 지나면 바뀌므로 설정으로 둔다: python -m app.scripts.list_models 로 내 키로 쓸 수 있는 모델 확인
    chat_model: str = "gemini-3.5-flash-lite"
    search_top_k: int = 5
    # 최고 유사도가 이 값 미만이면 LLM을 호출하지 않고 "근거 부족"으로 답한다.
    # 실제 임베딩 모델의 점수 분포에 의존하므로 /ai/search 로 관련/무관 질문 점수를 보고 조정한다 (Day 7에서 평가 세트로 튜닝).
    relevance_threshold: float = 0.5
    chat_rate_per_minute: int = 10  # 사용자별, 무료 호출량 보호
    max_question_chars: int = 1000

    # 문서 처리 한도 (무료 티어 호출량 보호)
    max_documents_per_user: int = 50
    upload_rate_per_minute: int = 5  # 업로드마다 임베딩 호출이 생기므로 질문과 별도로 제한
    max_pages: int = 150
    max_chunks_per_doc: int = 400
    chunk_size: int = 900  # 글자 수
    chunk_overlap: int = 150

    # 요약 (map-reduce): 긴 자료는 부분 요약 후 합친다. 호출 수는 summary_max_map_calls + 1 이하
    summary_batch_chars: int = 12000
    summary_max_map_calls: int = 6

    # 문제 생성
    quiz_source_chars: int = 12000  # 문제 출제에 쓰는 자료 발췌 총 글자 수 상한
    max_quizzes_per_user: int = 50
    max_attempts_per_quiz: int = 100  # 퀴즈 하나를 다시 푼 기록 보관 상한

    # 학습 분석: 한두 문제만 보고 '약하다'고 단정하지 않도록 최소 풀이 수를 둔다
    weak_min_attempts: int = 2  # 개념별로 이만큼 풀어야 취약 여부를 판정
    weak_accuracy: float = 0.7  # 이 값 미만이면 취약 개념
    advice_min_answers: int = 5  # AI 조언을 받으려면 최소로 풀어야 하는 문제 수
    trend_points: int = 10

    # 노트
    max_notes_per_user: int = 200
    max_note_chars: int = 20000


settings = Settings()

# 운영(HTTPS 쿠키)에서 기본 개발용 시크릿 사용 방지
if settings.cookie_secure and settings.jwt_secret.startswith("dev-only"):
    raise RuntimeError("운영 환경에서는 JWT_SECRET을 반드시 새로 설정해야 합니다.")
