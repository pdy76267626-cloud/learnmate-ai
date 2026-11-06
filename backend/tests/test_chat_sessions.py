import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.config import settings
from app.database.session import SessionLocal
from app.main import app
from app.models import ChatMessage, ChatSession
from app.services.llm import LLMAnswer, LLMError
from tests.conftest import signup

DOC_RAG = "코사인 유사도로 검색합니다 벡터 데이터베이스에 임베딩 저장 RAG 검색 증강 생성".encode()
Q = "코사인 유사도로 검색합니다 벡터"
Q_OFF = "축구 월드컵 우승국 역대 기록"


class FakeLLM:
    def __init__(self):
        self.calls = []

    def answer(self, question, hits):
        self.calls.append(question)
        return LLMAnswer(answerable=True, answer=f"답변: {question[:10]}", used_sources=[1])


@pytest.fixture(autouse=True)
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))
    monkeypatch.setattr(settings, "relevance_threshold", 0.1)
    f = FakeLLM()
    monkeypatch.setattr("app.services.llm.get_llm", lambda: f)
    return f


@pytest.fixture()
def other():
    with TestClient(app) as c:
        signup(c, email="b@example.com", nickname="other")
        yield c


def upload(c, name="rag.txt"):
    r = c.post("/api/v1/documents/upload", files={"file": (name, DOC_RAG, "text/plain")}, data={"subject": "RAG/LLM"})
    assert r.status_code == 201
    return r.json()["id"]


def chat(c, q=Q, **kw):
    return c.post("/api/v1/ai/chat", json={"question": q, **kw})


def count(model):
    with SessionLocal() as db:
        return db.scalar(select(func.count()).select_from(model))


def test_first_chat_creates_session_and_saves_both_messages_in_order(client):
    signup(client)
    upload(client)
    r = chat(client).json()
    sid = r["session_id"]
    detail = client.get(f"/api/v1/ai/sessions/{sid}").json()
    assert detail["title"] == Q
    roles = [m["role"] for m in detail["messages"]]
    assert roles == ["user", "assistant"]  # 같은 트랜잭션이어도 순서 보장
    user_msg, bot = detail["messages"]
    assert user_msg["content"] == Q and user_msg["sources"] == [] and user_msg["status"] is None
    assert bot["status"] == "answered" and bot["content"] == r["answer"]
    assert bot["sources"][0]["title"] == "rag.txt" and bot["sources"][0]["snippet"]


def test_long_question_title_is_truncated(client):
    signup(client)
    upload(client)
    sid = chat(client, Q + " " + "가" * 200).json()["session_id"]
    title = client.get("/api/v1/ai/sessions").json()[0]["title"]
    assert len(title) <= 41 and title.endswith("…")
    assert client.get(f"/api/v1/ai/sessions/{sid}").json()["title"] == title


def test_continuing_session_appends_messages_in_order(client):
    signup(client)
    upload(client)
    sid = chat(client, Q + " 하나").json()["session_id"]
    assert chat(client, Q + " 둘", session_id=sid).json()["session_id"] == sid
    assert chat(client, Q_OFF, session_id=sid).json()["status"] == "no_evidence"
    msgs = client.get(f"/api/v1/ai/sessions/{sid}").json()["messages"]
    assert [m["role"] for m in msgs] == ["user", "assistant"] * 3
    assert [m["content"] for m in msgs if m["role"] == "user"] == [Q + " 하나", Q + " 둘", Q_OFF]
    assert msgs[-1]["status"] == "no_evidence" and msgs[-1]["sources"] == []  # 거절도 상태 그대로 기록
    assert len(client.get("/api/v1/ai/sessions").json()) == 1  # 새 세션이 생기지 않음


def test_sessions_sorted_by_latest_activity(client):
    signup(client)
    upload(client)
    a = chat(client, Q + " A").json()["session_id"]
    b = chat(client, Q + " B").json()["session_id"]
    assert [s["id"] for s in client.get("/api/v1/ai/sessions").json()] == [b, a]
    chat(client, Q + " A again", session_id=a)  # 오래된 대화에 이어 쓰면 맨 위로
    assert [s["id"] for s in client.get("/api/v1/ai/sessions").json()] == [a, b]


def test_other_users_sessions_are_invisible_and_untouchable(client, other):
    signup(client)
    upload(client)
    mine = chat(client).json()["session_id"]
    upload(other)
    assert other.get("/api/v1/ai/sessions").json() == []
    assert other.get(f"/api/v1/ai/sessions/{mine}").status_code == 404
    assert other.delete(f"/api/v1/ai/sessions/{mine}").status_code == 404
    before = count(ChatMessage)
    assert chat(other, session_id=mine).status_code == 404  # 남의 대화에 이어쓰기 불가
    assert count(ChatMessage) == before  # 아무것도 저장되지 않음
    assert client.get(f"/api/v1/ai/sessions/{mine}").status_code == 200  # 원 소유자는 그대로


def test_unknown_session_is_404(client):
    signup(client)
    upload(client)
    assert client.get(f"/api/v1/ai/sessions/{uuid.uuid4()}").status_code == 404
    assert chat(client, session_id=str(uuid.uuid4())).status_code == 404
    assert count(ChatSession) == 0


def test_failed_turn_is_not_saved(client, monkeypatch):
    signup(client)
    upload(client)

    def boom():
        raise LLMError("AI 호출 한도에 도달했습니다.")

    monkeypatch.setattr("app.services.llm.get_llm", boom)
    assert chat(client).status_code == 503
    assert count(ChatSession) == 0 and count(ChatMessage) == 0  # 재시도 시 중복/빈 대화 방지


def test_rate_limited_turn_is_not_saved(client, monkeypatch):
    signup(client)
    upload(client)
    monkeypatch.setattr(settings, "chat_rate_per_minute", 1)
    assert chat(client).status_code == 200
    before = count(ChatMessage)
    assert chat(client).status_code == 429
    assert count(ChatMessage) == before


def test_delete_session_removes_messages(client):
    signup(client)
    upload(client)
    sid = chat(client).json()["session_id"]
    assert count(ChatMessage) == 2
    assert client.delete(f"/api/v1/ai/sessions/{sid}").status_code == 204
    assert client.get(f"/api/v1/ai/sessions/{sid}").status_code == 404
    assert count(ChatMessage) == 0 and count(ChatSession) == 0


def test_source_snapshot_survives_document_deletion(client):
    signup(client)
    did = upload(client)
    sid = chat(client).json()["session_id"]
    assert client.delete(f"/api/v1/documents/{did}").status_code == 204
    bot = client.get(f"/api/v1/ai/sessions/{sid}").json()["messages"][1]
    assert bot["sources"][0]["title"] == "rag.txt"  # 기록 화면에서 출처 제목이 사라지지 않음


def test_no_documents_turn_is_saved_with_status(client):
    signup(client)
    r = chat(client).json()
    assert r["status"] == "no_documents"
    bot = client.get(f"/api/v1/ai/sessions/{r['session_id']}").json()["messages"][1]
    assert bot["status"] == "no_documents"


def test_requires_login():
    with TestClient(app) as c:
        assert c.get("/api/v1/ai/sessions").status_code == 401
        assert c.get(f"/api/v1/ai/sessions/{uuid.uuid4()}").status_code == 401
        assert c.delete(f"/api/v1/ai/sessions/{uuid.uuid4()}").status_code == 401
