"""실패한 자료 '다시 시도': 같은 원본으로 다시 처리하고, 다시 해도 소용없는 실패나 남의 자료는 막는다."""

import os
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.config import settings
from app.database.session import SessionLocal
from app.main import app
from app.models import Document, DocumentChunk
from app.services.extraction import RetryableError
from tests.conftest import FakeEmbedder, make_pdf, signup
from tests.test_indexing import chunks_of, status_of, upload

API = "/api/v1/documents"
TEXT = "지도학습은 정답이 있는 데이터로 학습한다. 과적합은 훈련 데이터에만 맞는 현상이다. 반복해서 충분히 길게 씁니다.".encode()


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))
    return tmp_path / "uploads"


class Quota:
    """AI 호출 한도(429)로 실패하는 임베더. 켜고 끌 수 있다."""

    def __init__(self):
        self.fail = True
        self.good = FakeEmbedder()
        self.calls = 0

    def embed_documents(self, texts):
        self.calls += 1
        if self.fail:
            raise RetryableError("AI 임베딩 호출 한도에 도달했습니다. 잠시 후 다시 시도해 주세요.")
        return self.good.embed_documents(texts)


@pytest.fixture()
def quota(monkeypatch):
    q = Quota()
    monkeypatch.setattr("app.services.embeddings.get_embedder", lambda: q)
    return q


@pytest.fixture()
def me(client):
    signup(client)
    return client


@pytest.fixture()
def other():
    with TestClient(app) as c:
        signup(c, email="other@example.com", nickname="other")
        yield c


def files(root):
    return [f for _, _, fs in os.walk(root) for f in fs]


def test_quota_failure_keeps_file_and_offers_retry(me, quota, env):
    did = upload(me, "a.txt", TEXT, "text/plain")
    st = status_of(me, did)
    assert st["status"] == "failed" and "한도" in st["error_message"]
    assert len(files(env)) == 1 and chunks_of(did) == []
    row = next(d for d in me.get(API).json() if d["id"] == did)
    assert row["can_retry"] is True  # 목록 응답에도 포함


def test_retry_completes_with_same_file_and_cleans_up(me, quota, env):
    did = upload(me, "a.txt", TEXT, "text/plain")
    quota.fail = False  # 한도가 풀림
    r = me.post(f"{API}/{did}/retry")
    assert r.status_code == 202, r.text
    st = status_of(me, did)  # TestClient 는 백그라운드 작업이 끝난 뒤 응답한다
    assert st["status"] == "completed" and st["error_message"] is None and st["chunk_count"] > 0
    assert len(chunks_of(did)) == st["chunk_count"]
    assert files(env) == []  # 성공하면 원본은 지운다
    assert me.get(f"{API}/{did}").json()["can_retry"] is False
    assert me.post(f"{API}/{did}/retry").status_code == 409  # 완료된 자료는 재시도 불가


def test_retry_that_fails_again_stays_retryable_without_duplicate_chunks(me, quota, env):
    did = upload(me, "a.txt", TEXT, "text/plain")
    for _ in range(3):
        assert me.post(f"{API}/{did}/retry").status_code == 202
        st = status_of(me, did)
        assert st["status"] == "failed" and "한도" in st["error_message"]
        assert len(files(env)) == 1
    assert quota.calls == 4  # 업로드 1 + 재시도 3
    quota.fail = False
    me.post(f"{API}/{did}/retry")
    with SessionLocal() as db:
        n = db.scalar(select(func.count()).select_from(DocumentChunk).where(DocumentChunk.document_id == uuid.UUID(did)))
    assert n == status_of(me, did)["chunk_count"] > 0  # 조각이 중복 저장되지 않는다


def test_retry_state_is_processing_before_background_work(me, quota, monkeypatch):
    did = upload(me, "a.txt", TEXT, "text/plain")
    seen = []
    monkeypatch.setattr("app.api.documents.process_document", lambda _id: seen.append(_id))
    r = me.post(f"{API}/{did}/retry")
    assert r.json()["status"] == "processing" and r.json()["error_message"] is None
    assert seen == [uuid.UUID(did)]
    # 처리 중에 또 눌러도 작업이 중복으로 예약되지 않는다
    assert me.post(f"{API}/{did}/retry").status_code == 202
    assert seen == [uuid.UUID(did)]


def test_non_retryable_failures_cannot_be_retried(me, env):
    scanned = upload(me, "s.pdf", make_pdf([""]), "application/pdf")  # 글자가 없는 PDF
    st = status_of(me, scanned)
    assert st["status"] == "failed"
    assert files(env) == []  # 다시 해도 소용없는 실패는 원본을 지운다
    assert me.get(f"{API}/{scanned}").json()["can_retry"] is False
    r = me.post(f"{API}/{scanned}/retry")
    assert r.status_code == 409 and "다시 업로드" in r.json()["detail"]
    assert status_of(me, scanned)["status"] == "failed"  # 상태가 바뀌지 않는다


def test_retry_after_original_file_lost_is_refused(me, quota, env):
    did = upload(me, "a.txt", TEXT, "text/plain")
    for f in env.rglob("*.txt"):
        f.unlink()  # 예: 휘발성 디스크가 초기화됨
    assert me.get(f"{API}/{did}").json()["can_retry"] is False
    assert me.post(f"{API}/{did}/retry").status_code == 409
    assert status_of(me, did)["status"] == "failed"


def test_retry_after_server_restart(me, quota, env, monkeypatch):
    monkeypatch.setattr("app.api.documents.process_document", lambda _id: None)  # 처리 도중 서버가 죽은 상황
    did = upload(me, "a.txt", TEXT, "text/plain")
    assert status_of(me, did)["status"] == "processing"
    from app.services.indexing import fail_interrupted_documents

    assert fail_interrupted_documents() == 1
    assert me.get(f"{API}/{did}").json()["can_retry"] is True
    monkeypatch.undo()
    monkeypatch.setattr(settings, "upload_dir", str(env))
    quota.fail = False
    monkeypatch.setattr("app.services.embeddings.get_embedder", lambda: quota)
    assert me.post(f"{API}/{did}/retry").status_code == 202
    assert status_of(me, did)["status"] == "completed"


def test_delete_failed_document_removes_kept_file(me, quota, env):
    did = upload(me, "a.txt", TEXT, "text/plain")
    assert len(files(env)) == 1
    assert me.delete(f"{API}/{did}").status_code == 204
    assert files(env) == []


def test_retry_is_owner_only_and_leaves_no_trace(me, other, quota, env):
    did = upload(me, "a.txt", TEXT, "text/plain")
    quota.fail = False
    r = other.post(f"{API}/{did}/retry")
    ghost = other.post(f"{API}/{uuid.uuid4()}/retry")
    assert (r.status_code, r.json()) == (ghost.status_code, ghost.json()) and r.status_code == 404
    assert status_of(me, did)["status"] == "failed"  # 남의 요청으로 처리되지 않는다


def test_retry_uses_upload_rate_limit_and_blocked_retry_changes_nothing(me, quota, env, monkeypatch):
    monkeypatch.setattr(settings, "upload_rate_per_minute", 1)
    did = upload(me, "a.txt", TEXT, "text/plain")  # 한도 1회 소진
    calls = quota.calls
    r = me.post(f"{API}/{did}/retry")
    assert r.status_code == 429
    st = status_of(me, did)
    assert st["status"] == "failed" and quota.calls == calls  # 막힌 재시도는 AI 를 부르지 않고 상태도 그대로
    assert me.get(f"{API}/{did}").json()["can_retry"] is True


def test_login_required(client):
    assert client.post(f"{API}/{uuid.uuid4()}/retry").status_code == 401
