"""13일차 통합 점검: 모든 엔드포인트의 인증, 사용자 간 격리, 삭제 연쇄.

라우트 목록(OpenAPI)에서 자동으로 만들기 때문에, 새 엔드포인트를 추가하고 점검을 빠뜨리면 여기서 실패한다.
"""

import re
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.config import settings
from app.database.session import SessionLocal
from app.main import app
from app.models import (
    ChatMessage,
    ChatSession,
    Document,
    DocumentChunk,
    Question,
    Quiz,
    QuizAttempt,
    QuizAttemptSet,
    StudyAdvice,
    StudyNote,
    User,
)
from app.services.llm import LLMAdvice, LLMAnswer, LLMQuiz, LLMSummary, LLMWeakPoint
from tests.conftest import signup
from tests.test_quizzes import good

API = "/api/v1"
PUBLIC = {
    ("GET", f"{API}/health"),
    ("GET", f"{API}/health/db"),
    ("POST", f"{API}/auth/signup"),
    ("POST", f"{API}/auth/login"),
    ("POST", f"{API}/auth/logout"),
    # 비밀번호 찾기: 로그인 전에 쓰는 API (계정 존재 여부 비노출·횟수 제한은 test_account_recovery.py 에서 검증)
    ("GET", f"{API}/auth/features"),
    ("POST", f"{API}/auth/forgot-password"),
    ("POST", f"{API}/auth/reset-password"),
    ("POST", f"{API}/auth/reset-with-recovery"),
}
TEXT = ("지도학습은 정답이 있는 데이터로 학습한다.\n\n과적합은 훈련 데이터에만 맞는 현상이다.\n\n" * 3).encode()


class AllFake:
    """모든 AI 호출을 가짜로 대신한다. 호출 횟수를 세어 '막힌 요청은 AI를 안 부른다'를 확인한다."""

    def __init__(self):
        self.calls = 0

    def answer(self, q, hits):
        self.calls += 1
        return LLMAnswer(answerable=True, answer="가짜 답변", used_sources=[1])

    def summarize(self, text, *, partial):
        self.calls += 1
        return LLMSummary(summary="가짜 요약", concepts=["지도학습", "과적합"])

    def generate_quiz(self, contents):
        self.calls += 1
        return LLMQuiz(questions=[good(i, concept="과적합" if i % 2 else "지도학습") for i in range(5)])

    def advise(self, contents):
        self.calls += 1
        return LLMAdvice(summary="가짜 조언", weak_points=[LLMWeakPoint(concept="지도학습", advice="복습")], next_steps=["다시 풀기"])


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))
    monkeypatch.setattr(settings, "relevance_threshold", 0.1)
    monkeypatch.setattr(settings, "chat_rate_per_minute", 1000)  # 격리 점검 중에는 호출 제한에 걸리지 않게


@pytest.fixture()
def ai(monkeypatch):
    f = AllFake()
    monkeypatch.setattr("app.services.llm.get_llm", lambda: f)
    return f


@pytest.fixture()
def alice(client):
    signup(client, email="alice@example.com", nickname="alice")
    return client


@pytest.fixture()
def bob():
    with TestClient(app) as c:
        signup(c, email="bob@example.com", nickname="bob")
        yield c


def build_world(c):
    """alice 의 자료·요약·노트·퀴즈·풀이·대화·조언을 모두 만든다. 모든 id 를 돌려준다."""
    r = c.post(f"{API}/documents/upload", files={"file": ("a.txt", TEXT, "text/plain")}, data={"subject": "AI/ML"})
    assert r.status_code == 201, r.text
    doc = r.json()["id"]
    assert c.post(f"{API}/documents/{doc}/summary").status_code == 202
    assert c.get(f"{API}/documents/{doc}").json()["summary_status"] == "completed"
    note = c.post(f"{API}/notes", json={"title": "내 노트", "content": "비밀 메모", "document_id": doc}).json()["id"]
    quiz = c.post(f"{API}/quizzes/generate", json={"document_id": doc, "count": 5}).json()["id"]
    detail = c.get(f"{API}/quizzes/{quiz}").json()
    with SessionLocal() as db:
        qs = db.scalars(select(Question).where(Question.quiz_id == uuid.UUID(quiz))).all()
        answers = [{"question_id": str(q.id), "selected": (q.correct_answer + 1) % 4} for q in qs]  # 전부 오답
    attempt = c.post(f"{API}/quizzes/{quiz}/attempts", json={"answers": answers})
    assert attempt.status_code in (200, 201), attempt.text
    attempt_id = attempt.json()["attempt_id"] if "attempt_id" in attempt.json() else attempt.json()["id"]
    chat = c.post(f"{API}/ai/chat", json={"question": "지도학습은 정답이 있는 데이터로 학습한다"})
    assert chat.status_code == 200, chat.text
    session = chat.json()["session_id"]
    assert c.post(f"{API}/analytics/advice").status_code == 200
    return dict(doc=doc, note=note, quiz=quiz, attempt=attempt_id, session=session, qids=[a["question_id"] for a in answers], n_questions=len(detail["questions"]))


# ---------- 1. 인증: 모든 보호 엔드포인트가 비로그인을 막는다 ----------


def openapi_routes():
    for path, ops in app.openapi()["paths"].items():
        for method in ops:
            yield method.upper(), path


def fill(path):
    return re.sub(r"\{[^}]+\}", str(uuid.uuid4()), path)


def test_route_inventory_is_known():
    """라우트가 늘거나 줄면 이 테스트가 알려 준다 → 새 엔드포인트의 인증·격리 점검을 같이 추가할 것."""
    routes = set(openapi_routes())
    assert len(routes) == 40, sorted(routes)
    assert PUBLIC <= routes


@pytest.mark.parametrize("method,path", sorted(set(openapi_routes()) - PUBLIC))
def test_every_protected_route_requires_login(client, method, path):
    r = client.request(method, fill(path), json={})
    assert r.status_code == 401, f"{method} {path} -> {r.status_code}"
    assert r.json()["detail"] == "인증이 필요합니다."


@pytest.mark.parametrize("cookie", ["garbage", "a.b.c", ""])
def test_forged_or_malformed_token_is_rejected(client, cookie):
    client.cookies.set(settings.cookie_name, cookie)
    assert client.get(f"{API}/documents").status_code == 401


def test_token_of_deleted_user_is_rejected(alice):
    with SessionLocal() as db:
        db.query(User).delete()
        db.commit()
    assert alice.get(f"{API}/auth/me").status_code == 401
    assert alice.get(f"{API}/documents").status_code == 401


def test_token_signed_with_other_secret_is_rejected(alice, monkeypatch):
    monkeypatch.setattr(settings, "jwt_secret", "another-secret-0123456789abcdef0123456789")
    assert alice.get(f"{API}/auth/me").status_code == 401


# ---------- 2. 격리: bob 은 alice 의 어떤 것에도 접근할 수 없다 ----------


def other_users_requests(ids):
    d, n, q, a, s = ids["doc"], ids["note"], ids["quiz"], ids["attempt"], ids["session"]
    return [
        ("GET", f"{API}/documents/{d}", None),
        ("GET", f"{API}/documents/{d}/status", None),
        ("POST", f"{API}/documents/{d}/summary", None),
        ("DELETE", f"{API}/documents/{d}", None),
        ("PATCH", f"{API}/notes/{n}", {"content": "해킹"}),
        ("DELETE", f"{API}/notes/{n}", None),
        ("POST", f"{API}/notes", {"title": "t", "content": "c", "document_id": d}),
        ("GET", f"{API}/quizzes/{q}", None),
        ("DELETE", f"{API}/quizzes/{q}", None),
        ("GET", f"{API}/quizzes/{q}/attempts", None),
        ("POST", f"{API}/quizzes/{q}/attempts", {"answers": [{"question_id": ids["qids"][0], "selected": 0}]}),
        ("GET", f"{API}/quizzes/attempts/{a}", None),
        ("POST", f"{API}/quizzes/generate", {"document_id": d, "count": 5}),
        ("GET", f"{API}/ai/sessions/{s}", None),
        ("DELETE", f"{API}/ai/sessions/{s}", None),
        ("POST", f"{API}/ai/chat", {"question": "이어서", "session_id": s}),
        ("POST", f"{API}/ai/chat", {"question": "자료로 질문", "document_ids": [d]}),
        ("POST", f"{API}/ai/search", {"query": "지도학습", "document_ids": [d]}),
        ("POST", f"{API}/wrong-notes/retry", {"answers": [{"question_id": ids["qids"][0], "selected": 0}]}),
    ]


def test_bob_cannot_touch_alices_resources(alice, bob, ai):
    ids = build_world(alice)
    calls_before = ai.calls
    for method, path, body in other_users_requests(ids):
        r = bob.request(method, path, json=body) if body is not None else bob.request(method, path)
        assert r.status_code in (404, 422), f"{method} {path} -> {r.status_code} {r.text}"
        text = r.text
        for secret in ("비밀 메모", "정답 보기", "가짜 요약", "지도학습은 정답이 있는"):
            assert secret not in text, f"{method} {path} 이 alice 의 내용을 노출함"
    assert ai.calls == calls_before, "bob 의 막힌 요청이 AI 를 호출했다"

    # alice 의 데이터는 그대로
    with SessionLocal() as db:
        for model in (Document, StudyNote, Quiz, ChatSession, StudyAdvice, QuizAttemptSet):
            assert db.scalar(select(func.count()).select_from(model)) >= 1, model.__name__
        assert db.get(Document, uuid.UUID(ids["doc"])) is not None
        assert db.scalar(select(StudyNote.content)) == "비밀 메모"
    assert alice.get(f"{API}/documents/{ids['doc']}").status_code == 200


def test_bobs_lists_and_stats_are_empty(alice, bob, ai):
    build_world(alice)
    assert bob.get(f"{API}/documents").json() == []
    assert bob.get(f"{API}/notes").json() == []
    assert bob.get(f"{API}/quizzes").json() == []
    assert bob.get(f"{API}/ai/sessions").json() == []
    assert bob.get(f"{API}/analytics/advice").json() is None
    w = bob.get(f"{API}/wrong-notes", params={"state": "all"}).json()
    assert w["items"] == [] and w["counts"] == {"open": 0, "resolved": 0}
    s = bob.get(f"{API}/analytics/stats").json()
    assert s["overview"]["total_answers"] == 0 and s["concepts"] == [] and s["documents"] == [] and s["trend"] == []


def test_bobs_search_never_returns_alices_chunks(alice, bob, ai):
    build_world(alice)
    r = bob.post(f"{API}/ai/search", json={"query": "지도학습은 정답이 있는 데이터로 학습한다"})
    assert r.status_code == 200 and r.json()["hits"] == []
    r = bob.post(f"{API}/ai/chat", json={"question": "지도학습은 정답이 있는 데이터로 학습한다"})
    assert r.status_code == 200 and r.json()["status"] == "no_documents" and r.json()["sources"] == []


def test_not_found_is_same_for_other_users_and_missing_ids(alice, bob, ai):
    """남의 것과 존재하지 않는 것의 응답이 같아야 id 존재 여부를 알아낼 수 없다."""
    ids = build_world(alice)
    mine = {"doc": ids["doc"], "quiz": ids["quiz"], "attempt": ids["attempt"], "session": ids["session"], "note": ids["note"]}
    probes = [
        ("GET", "documents/{}", "doc"),
        ("GET", "documents/{}/status", "doc"),
        ("DELETE", "documents/{}", "doc"),
        ("GET", "quizzes/{}", "quiz"),
        ("GET", "quizzes/{}/attempts", "quiz"),
        ("GET", "quizzes/attempts/{}", "attempt"),
        ("GET", "ai/sessions/{}", "session"),
        ("DELETE", "notes/{}", "note"),
    ]
    for method, tpl, kind in probes:
        real = bob.request(method, f"{API}/{tpl.format(mine[kind])}")
        ghost = bob.request(method, f"{API}/{tpl.format(uuid.uuid4())}")
        assert (real.status_code, real.json()) == (ghost.status_code, ghost.json()), tpl


def test_bob_cannot_attach_a_note_or_quiz_to_alices_document(alice, bob, ai):
    ids = build_world(alice)
    before = alice.get(f"{API}/notes").json()
    r = bob.post(f"{API}/notes", json={"title": "x", "content": "y", "document_id": ids["doc"]})
    assert r.status_code == 404
    assert alice.get(f"{API}/notes").json() == before and bob.get(f"{API}/notes").json() == []


def test_two_users_same_filename_do_not_collide(alice, bob, ai):
    a = alice.post(f"{API}/documents/upload", files={"file": ("same.txt", b"alice only text here", "text/plain")}, data={"subject": "AI/ML"}).json()
    b = bob.post(f"{API}/documents/upload", files={"file": ("same.txt", b"bob only text here", "text/plain")}, data={"subject": "AI/ML"}).json()
    assert a["id"] != b["id"]
    with SessionLocal() as db:
        pa, pb = (db.get(Document, uuid.UUID(x["id"])).file_path for x in (a, b))
    assert pa != pb
    alice.delete(f"{API}/documents/{a['id']}")
    assert bob.get(f"{API}/documents/{b['id']}").status_code == 200  # alice 가 지워도 bob 파일은 그대로


# ---------- 3. 삭제 연쇄 ----------


def counts():
    with SessionLocal() as db:
        return {m.__name__: db.scalar(select(func.count()).select_from(m)) for m in (Document, DocumentChunk, StudyNote, Quiz, Question, QuizAttemptSet, QuizAttempt, ChatSession, ChatMessage)}


def test_deleting_document_removes_chunks_and_file_but_keeps_study_records(alice, ai):
    import os

    ids = build_world(alice)
    with SessionLocal() as db:
        path = db.get(Document, uuid.UUID(ids["doc"])).file_path
    assert not os.path.exists(path)  # 원본은 인덱싱이 끝나면 지운다(설계)
    assert counts()["DocumentChunk"] > 0
    assert alice.delete(f"{API}/documents/{ids['doc']}").status_code == 204
    c = counts()
    assert c["Document"] == 0 and c["DocumentChunk"] == 0
    leftovers = [f for _, _, fs in os.walk(settings.upload_dir) for f in fs]
    assert leftovers == []
    # 학습 기록(노트·퀴즈·풀이·대화)은 남고 출처만 비어 있다
    assert c["StudyNote"] == 1 and c["Quiz"] == 1 and c["QuizAttempt"] == ids["n_questions"] and c["ChatSession"] == 1
    note = alice.get(f"{API}/notes").json()[0]
    assert note["document_id"] is None and note["content"] == "비밀 메모"
    assert alice.get(f"{API}/quizzes/{ids['quiz']}").status_code == 200
    w = alice.get(f"{API}/wrong-notes").json()
    assert w["counts"]["open"] == ids["n_questions"] and all(i["source"] is None for i in w["items"])
    assert alice.get(f"{API}/analytics/stats").json()["overview"]["total_answers"] == ids["n_questions"]
    assert alice.get(f"{API}/analytics/stats").json()["documents"][0]["title"] == "(삭제된 자료)"


def test_deleting_quiz_removes_questions_attempts_and_wrong_notes(alice, ai):
    ids = build_world(alice)
    assert alice.delete(f"{API}/quizzes/{ids['quiz']}").status_code == 204
    c = counts()
    assert c["Quiz"] == c["Question"] == c["QuizAttemptSet"] == c["QuizAttempt"] == 0
    assert alice.get(f"{API}/wrong-notes", params={"state": "all"}).json()["items"] == []
    st = alice.get(f"{API}/analytics/stats").json()
    assert st["overview"]["total_answers"] == 0 and st["concepts"] == []
    assert alice.get(f"{API}/documents/{ids['doc']}").status_code == 200  # 자료는 그대로


def test_deleting_chat_session_removes_messages_only(alice, ai):
    ids = build_world(alice)
    assert counts()["ChatMessage"] == 2
    assert alice.delete(f"{API}/ai/sessions/{ids['session']}").status_code == 204
    c = counts()
    assert c["ChatSession"] == 0 and c["ChatMessage"] == 0 and c["Document"] == 1


def test_deleting_user_row_cascades_everything(alice, bob, ai):
    """계정 삭제 기능은 없지만, DB 수준에서 사용자를 지우면 그 사람의 모든 데이터가 함께 사라지고 다른 사용자는 그대로여야 한다."""
    build_world(alice)
    bob.post(f"{API}/documents/upload", files={"file": ("b.txt", b"bob text content here", "text/plain")}, data={"subject": "AI/ML"})
    with SessionLocal() as db:
        db.delete(db.scalar(select(User).where(User.email == "alice@example.com")))
        db.commit()
    c = counts()
    assert c["Document"] == 1  # bob 의 것만
    assert all(v == 0 for k, v in c.items() if k != "Document" and k != "DocumentChunk")
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(StudyAdvice)) == 0
        owners = set(db.scalars(select(DocumentChunk.user_id)).all())
        assert owners == {db.scalar(select(User.id))}


# ---------- 4. 호출량 제한: 모든 AI 엔드포인트 ----------


def ai_actions(c, ids):
    """(이름, 요청 함수). 모두 AI/임베딩을 부르는 엔드포인트다."""
    return [
        ("chat", lambda: c.post(f"{API}/ai/chat", json={"question": "지도학습이란"})),
        ("search", lambda: c.post(f"{API}/ai/search", json={"query": "지도학습"})),
        ("summary", lambda: c.post(f"{API}/documents/{ids['doc']}/summary")),
        ("quiz", lambda: c.post(f"{API}/quizzes/generate", json={"document_id": ids["doc"], "count": 5})),
    ]


def test_every_ai_endpoint_shares_the_per_user_limit_and_blocked_calls_have_no_effect(alice, bob, ai, monkeypatch):
    ids = build_world(alice)
    monkeypatch.setattr(settings, "chat_rate_per_minute", 1)  # 이미 build_world 에서 쓴 호출은 reset 으로 비운다
    from app.core import ratelimit

    ratelimit.reset()
    # 한도 1: 첫 호출만 통과, 이후 모든 AI 엔드포인트는 429
    assert alice.post(f"{API}/ai/search", json={"query": "지도학습"}).status_code == 200
    before_calls = ai.calls
    with SessionLocal() as db:
        n_sessions = db.scalar(select(func.count()).select_from(ChatSession))
        n_quizzes = db.scalar(select(func.count()).select_from(Quiz))
        n_msgs = db.scalar(select(func.count()).select_from(ChatMessage))
        summary_before = db.get(Document, uuid.UUID(ids["doc"])).summary
        advice_before = db.scalar(select(StudyAdvice.generated_at))
    blocked = [(name, fn()) for name, fn in ai_actions(alice, ids)]
    # 학습 조언은 새로 푼 문제가 있어야 AI 를 부르므로, 새로 풀어 둔 상태를 만든다
    with SessionLocal() as db:
        db.query(StudyAdvice).update({"answers_at_generation": 0})
        db.commit()
    blocked.append(("advice", alice.post(f"{API}/analytics/advice")))
    for name, r in blocked:
        assert r.status_code == 429, f"{name} -> {r.status_code}"
    assert ai.calls == before_calls
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(ChatSession)) == n_sessions
        assert db.scalar(select(func.count()).select_from(ChatMessage)) == n_msgs
        assert db.scalar(select(func.count()).select_from(Quiz)) == n_quizzes
        assert db.get(Document, uuid.UUID(ids["doc"])).summary == summary_before
        assert db.get(Document, uuid.UUID(ids["doc"])).summary_status == "completed"  # 요약이 'processing' 에 갇히지 않는다
        assert db.scalar(select(StudyAdvice.generated_at)) == advice_before
    # 한도는 사용자별: bob 은 영향 없음
    assert bob.post(f"{API}/ai/search", json={"query": "지도학습"}).status_code == 200
    # 읽기 전용 엔드포인트는 한도와 무관
    for path in ("documents", "quizzes", "notes", "ai/sessions", "wrong-notes", "analytics/stats", "analytics/advice"):
        assert alice.get(f"{API}/{path}").status_code == 200, path


def test_validation_errors_do_not_consume_the_limit(alice, ai, monkeypatch):
    monkeypatch.setattr(settings, "chat_rate_per_minute", 2)
    for _ in range(5):
        assert alice.post(f"{API}/ai/chat", json={"question": "   "}).status_code == 422
        assert alice.post(f"{API}/ai/search", json={"query": ""}).status_code == 422
        assert alice.post(f"{API}/quizzes/generate", json={"document_id": str(uuid.uuid4()), "count": 5}).status_code == 404
    assert alice.post(f"{API}/ai/search", json={"query": "지도학습"}).status_code == 200


def test_upload_has_its_own_limit_and_document_cap(alice, bob, ai, monkeypatch):
    monkeypatch.setattr(settings, "upload_rate_per_minute", 2)
    up = lambda c, i: c.post(f"{API}/documents/upload", files={"file": (f"d{i}.txt", TEXT, "text/plain")}, data={"subject": "AI/ML"})  # noqa: E731
    assert [up(alice, i).status_code for i in range(2)] == [201, 201]
    r = up(alice, 2)
    assert r.status_code == 429
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Document)) == 2  # 막힌 업로드는 기록도 파일도 남기지 않는다
    import os

    assert [f for _, _, fs in os.walk(settings.upload_dir) for f in fs] == []
    assert up(bob, 0).status_code == 201  # 사용자별
    # 업로드 한도는 질문 한도를 소모하지 않는다
    assert alice.post(f"{API}/ai/search", json={"query": "지도학습"}).status_code == 200

    from app.core import ratelimit

    ratelimit.reset()
    monkeypatch.setattr(settings, "max_documents_per_user", 2)
    r = up(alice, 3)
    assert r.status_code == 409 and "최대 2개" in r.json()["detail"]
    alice_docs = alice.get(f"{API}/documents").json()
    assert alice.delete(f"{API}/documents/{alice_docs[0]['id']}").status_code == 204
    assert up(alice, 4).status_code == 201  # 지우면 다시 올릴 수 있다


# ---------- 5. 오류 처리: AI 가 망가져도 상태가 일관된다 ----------

SECRET = "SECRET-INTERNAL-DETAIL-xyz"


class Boom:
    """모든 AI 호출이 예상 밖 예외(내부 정보 포함)로 실패."""

    def __getattr__(self, name):
        def fail(*a, **k):
            raise RuntimeError(SECRET)

        return fail


def test_unexpected_ai_failures_never_leak_and_never_leave_work_stuck(alice, ai, monkeypatch):
    ids = build_world(alice)
    from app.core import ratelimit

    ratelimit.reset()
    monkeypatch.setattr("app.services.llm.get_llm", lambda: Boom())
    soft = TestClient(app, raise_server_exceptions=False)
    soft.cookies.update(alice.cookies)

    # 백그라운드 작업: 요약/문제 생성 실패는 상태로 남고, 예외 내용은 노출되지 않는다
    assert alice.post(f"{API}/documents/{ids['doc']}/summary").status_code == 202
    d = alice.get(f"{API}/documents/{ids['doc']}").json()
    assert d["summary_status"] == "failed" and SECRET not in str(d)
    assert d["summary"] == "가짜 요약"  # 실패해도 이전 요약은 그대로
    q = alice.post(f"{API}/quizzes/generate", json={"document_id": ids["doc"], "count": 5}).json()
    got = alice.get(f"{API}/quizzes/{q['id']}").json()
    assert got["status"] == "failed" and SECRET not in str(got) and got["questions"] == []
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Question).where(Question.quiz_id == uuid.UUID(q["id"]))) == 0
    assert alice.delete(f"{API}/quizzes/{q['id']}").status_code == 204  # 실패한 퀴즈도 지울 수 있다

    # 동기 호출: 질문/조언이 예상 밖 예외로 실패해도 응답에 내부 정보가 없고 저장도 안 된다
    with SessionLocal() as db:
        db.query(StudyAdvice).update({"answers_at_generation": 0})
        db.commit()
    n_msgs = counts()["ChatMessage"]
    for method, path, body in [
        ("POST", f"{API}/ai/chat", {"question": "지도학습은 정답이 있는 데이터로 학습한다"}),
        ("POST", f"{API}/analytics/advice", None),
    ]:
        r = soft.request(method, path, json=body) if body else soft.request(method, path)
        assert r.status_code >= 500 and SECRET not in r.text, path
    assert counts()["ChatMessage"] == n_msgs
    assert alice.get(f"{API}/analytics/advice").json()["advice"]["summary"] == "가짜 조언"  # 이전 조언 보존


def test_embedding_failure_on_upload_marks_document_failed_without_chunks_and_keeps_file_for_retry(alice, monkeypatch):
    class BadEmbedder:
        def embed_documents(self, texts):
            raise RuntimeError(SECRET)

    monkeypatch.setattr("app.services.embeddings.get_embedder", lambda: BadEmbedder())
    r = alice.post(f"{API}/documents/upload", files={"file": ("a.txt", TEXT, "text/plain")}, data={"subject": "AI/ML"})
    assert r.status_code == 201
    d = alice.get(f"{API}/documents/{r.json()['id']}").json()
    assert d["status"] == "failed" and SECRET not in str(d)
    assert counts()["DocumentChunk"] == 0
    import os

    # 예상 밖 오류는 일시적일 수 있어 원본을 남기고 '다시 시도'를 허용한다. 문서를 지우면 원본도 사라진다.
    assert d["can_retry"] is True
    assert len([f for _, _, fs in os.walk(settings.upload_dir) for f in fs]) == 1
    assert alice.delete(f"{API}/documents/{r.json()['id']}").status_code == 204
    assert [f for _, _, fs in os.walk(settings.upload_dir) for f in fs] == []


def test_background_work_on_a_deleted_document_is_harmless(alice, ai):
    """작업이 도는 사이 자료를 지운 경우: 예외 없이 끝나고 찌꺼기를 남기지 않는다."""
    from app.services.indexing import process_document
    from app.services.quiz_service import generate_quiz as gen_quiz  # noqa: F401
    from app.services.summarizer import generate_summary

    ids = build_world(alice)
    doc = uuid.UUID(ids["doc"])
    assert alice.delete(f"{API}/documents/{ids['doc']}").status_code == 204
    before = counts()
    process_document(doc)
    generate_summary(doc)
    assert counts() == before
