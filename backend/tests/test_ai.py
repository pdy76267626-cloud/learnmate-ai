import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import settings
from app.database.session import SessionLocal
from app.main import app
from app.models import Document
from app.services.llm import LLMAnswer, LLMError
from tests.conftest import make_pdf, signup

DOC_RAG = "코사인 유사도로 검색합니다 벡터 데이터베이스에 임베딩 저장 RAG 검색 증강 생성".encode()
DOC_PY = "파이썬 리스트 컴프리헨션 반복문 간단 표현 제너레이터 메모리 절약".encode()
Q_RAG = "코사인 유사도로 검색합니다 벡터"
Q_OFFTOPIC = "축구 월드컵 우승국 역대 기록"


class FakeLLM:
    def __init__(self):
        self.calls = []
        self.reply = lambda q, hits: LLMAnswer(answerable=True, answer="가짜 답변입니다.", used_sources=[1])

    def answer(self, question, hits):
        self.calls.append((question, hits))
        return self.reply(question, hits)


@pytest.fixture(autouse=True)
def tmp_uploads(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))


@pytest.fixture(autouse=True)
def low_threshold(monkeypatch):
    # 가짜 임베더는 단어 겹침 기반이라 점수가 낮게 나오므로 임계값을 낮춘다
    monkeypatch.setattr(settings, "relevance_threshold", 0.1)


@pytest.fixture()
def fake_llm(monkeypatch):
    f = FakeLLM()
    monkeypatch.setattr("app.services.llm.get_llm", lambda: f)
    return f


@pytest.fixture()
def other():
    with TestClient(app) as c:
        signup(c, email="b@example.com", nickname="other")
        yield c


def upload(c, name, data, mime="text/plain"):
    r = c.post("/api/v1/documents/upload", files={"file": (name, data, mime)}, data={"subject": "RAG/LLM"})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def search(c, q=Q_RAG, **kw):
    return c.post("/api/v1/ai/search", json={"query": q, **kw})


def chat(c, q=Q_RAG, **kw):
    return c.post("/api/v1/ai/chat", json={"question": q, **kw})


# ---------- 검색 ----------


def test_search_ranks_relevant_chunk_first_with_metadata(client):
    signup(client)
    a = upload(client, "rag.txt", DOC_RAG)
    upload(client, "py.txt", DOC_PY)
    body = search(client).json()
    hits = body["hits"]
    assert body["threshold"] == settings.relevance_threshold
    assert hits[0]["document_id"] == a and hits[0]["title"] == "rag.txt"
    assert hits[0]["page"] is None  # txt 는 페이지 없음
    scores = [h["score"] for h in hits]
    assert scores == sorted(scores, reverse=True) and scores[0] > scores[-1]


def test_search_returns_pdf_page_number(client):
    signup(client)
    pdf = make_pdf(["첫 페이지 파이썬 리스트 컴프리헨션 설명입니다", "둘째 페이지 코사인 유사도로 검색합니다 벡터 설명입니다"])
    upload(client, "n.pdf", pdf, "application/pdf")
    assert search(client).json()["hits"][0]["page"] == 2


def test_search_limited_by_document_ids_and_top_k(client):
    signup(client)
    upload(client, "rag.txt", DOC_RAG)
    b = upload(client, "py.txt", DOC_PY)
    hits = search(client, document_ids=[b]).json()["hits"]
    assert hits and {h["document_id"] for h in hits} == {b}
    assert len(search(client, top_k=1).json()["hits"]) == 1


def test_search_never_returns_other_users_chunks(client, other):
    signup(client)
    mine = upload(client, "rag.txt", DOC_RAG)
    theirs = upload(other, "rag.txt", DOC_RAG)  # 완전히 같은 내용
    assert {h["document_id"] for h in search(client).json()["hits"]} == {mine}
    assert {h["document_id"] for h in search(other).json()["hits"]} == {theirs}
    # 남의 문서 id 를 지정하면 존재 여부도 숨기고 404
    assert search(client, document_ids=[theirs]).status_code == 404
    assert search(client, document_ids=[str(uuid.uuid4())]).status_code == 404


def test_search_excludes_non_completed_documents(client):
    signup(client)
    a = upload(client, "rag.txt", DOC_RAG)
    with SessionLocal() as db:
        d = db.scalar(select(Document))
        d.status = "failed"
        db.commit()
    assert search(client).json()["hits"] == []
    assert search(client, document_ids=[a]).status_code == 400


# ---------- 채팅 ----------


def test_chat_answers_with_sources_from_metadata(client, fake_llm):
    signup(client)
    a = upload(client, "rag.txt", DOC_RAG)
    upload(client, "py.txt", DOC_PY)
    r = chat(client)
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "answered" and body["answer"] == "가짜 답변입니다."
    assert [s["document_id"] for s in body["sources"]] == [a]
    assert body["sources"][0]["title"] == "rag.txt" and body["sources"][0]["snippet"]
    assert body["top_score"] >= settings.relevance_threshold


def test_chat_sources_cannot_be_forged_by_model_text(client, fake_llm):
    signup(client)
    upload(client, "rag.txt", DOC_RAG)
    fake_llm.reply = lambda q, h: LLMAnswer(
        answerable=True, answer="출처: 존재하지않는.pdf 99페이지", used_sources=[1]
    )
    body = chat(client).json()
    assert body["sources"][0]["title"] == "rag.txt"
    assert all("존재하지않는" not in s["title"] for s in body["sources"])


def test_llm_only_receives_own_documents(client, other, fake_llm):
    signup(client)
    mine = upload(client, "rag.txt", DOC_RAG)
    upload(other, "rag.txt", DOC_RAG)
    chat(client)
    _, hits = fake_llm.calls[0]
    assert {str(h.document_id) for h in hits} == {mine}


def test_chat_no_evidence_skips_llm(client, fake_llm):
    signup(client)
    upload(client, "rag.txt", DOC_RAG)
    body = chat(client, Q_OFFTOPIC).json()
    assert body["status"] == "no_evidence" and body["sources"] == []
    assert "근거" in body["answer"]
    assert fake_llm.calls == []  # 관련 없으면 LLM 호출(무료 한도) 자체를 하지 않는다


def test_chat_model_declines(client, fake_llm):
    signup(client)
    upload(client, "rag.txt", DOC_RAG)
    fake_llm.reply = lambda q, h: LLMAnswer(answerable=False, answer="", used_sources=[])
    body = chat(client).json()
    assert body["status"] == "no_evidence" and body["sources"] == []


@pytest.mark.parametrize("cited,expected", [([99], 0), ([], 0), ([0, -1], 0), ([99, 1], 1), ([1, 1, 1], 1)])
def test_chat_citation_validation(client, fake_llm, cited, expected):
    signup(client)
    upload(client, "rag.txt", DOC_RAG)
    fake_llm.reply = lambda q, h: LLMAnswer(answerable=True, answer="답", used_sources=cited)
    body = chat(client).json()
    assert len(body["sources"]) == expected
    assert body["status"] == ("answered" if expected else "no_evidence")  # 인용 없는 답변은 신뢰하지 않음


def test_chat_blank_answer_is_rejected(client, fake_llm):
    signup(client)
    upload(client, "rag.txt", DOC_RAG)
    fake_llm.reply = lambda q, h: LLMAnswer(answerable=True, answer="   ", used_sources=[1])
    assert chat(client).json()["status"] == "no_evidence"


def test_chat_without_documents_makes_no_ai_calls(client, fake_llm, fake_embedder):
    signup(client)
    body = chat(client).json()
    assert body["status"] == "no_documents" and body["sources"] == []
    assert fake_embedder.queries == [] and fake_llm.calls == []


def test_chat_with_document_ids_scope(client, fake_llm):
    signup(client)
    upload(client, "rag.txt", DOC_RAG)
    b = upload(client, "py.txt", DOC_PY)
    chat(client, "파이썬 리스트 컴프리헨션", document_ids=[b])
    assert {str(h.document_id) for h in fake_llm.calls[0][1]} == {b}


# ---------- 오류/제한/검증 ----------


def test_llm_failure_maps_to_503_with_message(client, monkeypatch):
    signup(client)
    upload(client, "rag.txt", DOC_RAG)

    def boom():
        raise LLMError("AI 호출 한도에 도달했습니다.")

    monkeypatch.setattr("app.services.llm.get_llm", boom)
    r = chat(client)
    assert r.status_code == 503 and "한도" in r.json()["detail"]


def test_missing_key_is_503_not_500(client, monkeypatch):
    signup(client)
    upload(client, "rag.txt", DOC_RAG)
    from app.services import llm as llm_mod

    monkeypatch.setattr("app.services.llm.get_llm", llm_mod.get_llm)
    monkeypatch.setattr(settings, "gemini_api_key", "")
    r = chat(client)
    assert r.status_code == 503 and "AI 키" in r.json()["detail"]


def test_rate_limit_per_user(client, other, fake_llm, monkeypatch):
    signup(client)
    upload(client, "rag.txt", DOC_RAG)
    upload(other, "rag.txt", DOC_RAG)
    monkeypatch.setattr(settings, "chat_rate_per_minute", 2)
    assert chat(client).status_code == 200
    assert search(client).status_code == 200  # 검색도 같은 한도를 공유
    assert chat(client).status_code == 429
    assert chat(other).status_code == 200  # 다른 사용자는 영향 없음


def test_rate_limit_window_expires(monkeypatch):
    from app.core import ratelimit

    monkeypatch.setattr(settings, "chat_rate_per_minute", 2)
    uid = uuid.uuid4()
    for t in (0, 1):
        ratelimit.check_ai_rate_limit(uid, now=t)
    with pytest.raises(Exception):
        ratelimit.check_ai_rate_limit(uid, now=2)
    ratelimit.check_ai_rate_limit(uid, now=61)  # 60초 지나면 다시 가능


@pytest.mark.parametrize("q", ["", "   ", "가" * 1001])
def test_question_validation(client, q):
    signup(client)
    assert chat(client, q).status_code == 422
    assert search(client, q).status_code == 422


def test_requires_login():
    with TestClient(app) as c:
        assert chat(c).status_code == 401
        assert search(c).status_code == 401
