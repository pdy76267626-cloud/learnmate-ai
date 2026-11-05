import os

# app import 전에 테스트 DB로 교체
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://learnmate:learnmate@localhost:5432/learnmate_test"
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database.session import Base, engine, init_db  # noqa: E402
from app.main import app  # noqa: E402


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
