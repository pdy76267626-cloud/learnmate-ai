import hashlib
import math
import os
import re

# app import 전에 테스트 DB로 교체
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://learnmate:learnmate@localhost:5432/learnmate_test"
)

import pymupdf  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.database.session import Base, engine, init_db  # noqa: E402
from app.main import app  # noqa: E402


class FakeEmbedder:
    """단어 해시 기반 결정적 임베딩. 같은 단어를 공유할수록 코사인 유사도가 높다."""

    calls: list[list[str]]

    def __init__(self):
        self.calls = []
        self.queries = []

    @staticmethod
    def _vec(text: str) -> list[float]:
        v = [0.0] * settings.embedding_dim
        for tok in re.findall(r"\w+", text.lower()):
            h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
            v[h % settings.embedding_dim] += 1.0
        norm = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / norm for x in v]

    def embed_documents(self, texts):
        self.calls.append(list(texts))
        return [self._vec(t) for t in texts]

    def embed_query(self, text):
        self.queries.append(text)
        return self._vec(text)


@pytest.fixture(autouse=True)
def fake_embedder(monkeypatch):
    fake = FakeEmbedder()
    monkeypatch.setattr("app.services.embeddings.get_embedder", lambda: fake)
    return fake


@pytest.fixture(autouse=True)
def clean_db():
    Base.metadata.drop_all(engine)
    init_db()
    yield


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def signup(client: TestClient, email="a@example.com", password="password123", nickname="tester"):
    return client.post(
        "/api/v1/auth/signup", json={"email": email, "password": password, "nickname": nickname}
    )


def make_pdf(pages: list[str]) -> bytes:
    """페이지별 텍스트를 가진 실제 PDF 바이트. 빈 문자열은 텍스트 없는 페이지(스캔본 흉내)."""
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        if text:
            page.insert_textbox(pymupdf.Rect(50, 50, 550, 780), text, fontname="korea", fontsize=11)
    return doc.tobytes()


@pytest.fixture(autouse=True)
def reset_rate_limit():
    from app.core import ratelimit

    ratelimit.reset()
    yield
    ratelimit.reset()
