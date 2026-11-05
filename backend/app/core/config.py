from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://learnmate:learnmate@localhost:5432/learnmate"
    jwt_secret: str = "dev-only-secret-change-me-0123456789abcdef"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60 * 24  # 1일
    cookie_name: str = "access_token"
    cookie_secure: bool = False  # 배포(HTTPS)에서는 true
    gemini_api_key: str = ""

    # 업로드 제한
    max_upload_mb: int = 20
    upload_dir: str = "storage/uploads"

    # 임베딩 (Gemini embedding 모델을 768차원으로 사용)
    embedding_dim: int = 768
    embedding_model: str = "gemini-embedding-001"
    embedding_batch_size: int = 50

    # 문서 처리 한도 (무료 티어 호출량 보호)
    max_pages: int = 150
    max_chunks_per_doc: int = 400
    chunk_size: int = 900  # 글자 수
    chunk_overlap: int = 150


settings = Settings()

# 운영(HTTPS 쿠키)에서 기본 개발용 시크릿 사용 방지
if settings.cookie_secure and settings.jwt_secret.startswith("dev-only"):
    raise RuntimeError("운영 환경에서는 JWT_SECRET을 반드시 새로 설정해야 합니다.")
