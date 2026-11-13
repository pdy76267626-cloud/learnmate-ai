import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import settings
from app.database.session import SessionLocal
from app.main import app
from app.models import Document, DocumentChunk
from tests.conftest import make_pdf, signup

PDF = make_pdf(["RAG는 검색 증강 생성입니다. 외부 지식을 검색해 답변에 활용합니다."])
TXT = "RAG는 검색 증강 생성입니다. 외부 지식을 검색해 답변에 활용합니다.".encode()


@pytest.fixture(autouse=True)
def tmp_uploads(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))
    return tmp_path / "uploads"


@pytest.fixture()
def no_pipeline(monkeypatch):
    """백그라운드 처리를 건너뛰어 'processing' 상태·원본 파일이 남은 상태를 테스트."""
    monkeypatch.setattr("app.api.documents.process_document", lambda _id: None)


@pytest.fixture()
def other():
    with TestClient(app) as c:
        signup(c, email="b@example.com", nickname="other")
        yield c


def upload(c, name="a.pdf", data=PDF, mime="application/pdf", subject="RAG/LLM"):
    return c.post(
        "/api/v1/documents/upload",
        files={"file": (name, data, mime)},
        data={"subject": subject},
    )


def test_requires_login():
    with TestClient(app) as c:
        assert c.get("/api/v1/documents").status_code == 401
        assert upload(c).status_code == 401


def test_upload_pdf_and_txt_are_indexed(client, tmp_uploads):
    signup(client)
    r = upload(client)
    assert r.status_code == 201
    assert "file_path" not in r.json()  # 서버 경로 노출 금지
    assert upload(client, "n.txt", TXT, "text/plain").status_code == 201

    docs = client.get("/api/v1/documents").json()
    assert len(docs) == 2
    assert all(d["status"] == "completed" and d["chunk_count"] > 0 for d in docs)
    assert {d["file_type"] for d in docs} == {"pdf", "txt"}
    assert not list(tmp_uploads.rglob("*.*"))  # 처리 후 원본은 삭제됨


def test_upload_response_is_processing_then_status_completed(client):
    signup(client)
    body = upload(client).json()
    assert body["title"] == "a.pdf" and body["subject"] == "RAG/LLM"
    st = client.get(f"/api/v1/documents/{body['id']}/status").json()
    assert st["status"] == "completed" and st["chunk_count"] > 0 and st["error_message"] is None


@pytest.mark.parametrize(
    "name,data,mime",
    [
        ("evil.exe", b"MZ\x90\x00", "application/octet-stream"),
        ("fake.pdf", b"not a pdf at all", "application/pdf"),  # 매직바이트 불일치
        ("a.pdf", PDF, "text/plain"),  # MIME 불일치
        ("bin.txt", b"abc\x00def", "text/plain"),  # 바이너리
        ("empty.txt", b"", "text/plain"),
        ("noext", b"hello", "text/plain"),
    ],
)
def test_rejects_invalid_files(client, tmp_uploads, name, data, mime):
    signup(client)
    assert upload(client, name, data, mime).status_code == 400
    assert not list(tmp_uploads.rglob("*.*"))  # 거부된 파일은 디스크에 남지 않음
    assert client.get("/api/v1/documents").json() == []


def test_rejects_too_large(client, tmp_uploads, monkeypatch):
    signup(client)
    monkeypatch.setattr(settings, "max_upload_mb", 1)
    r = upload(client, "big.txt", b"a" * (1024 * 1024 + 1), "text/plain")
    assert r.status_code == 413
    assert not list(tmp_uploads.rglob("*.*"))


def test_path_traversal_filename_is_sanitized(client, tmp_uploads, no_pipeline):
    signup(client)
    r = upload(client, "../../etc/evil.txt", TXT, "text/plain")
    assert r.status_code == 201
    assert r.json()["title"] == "evil.txt"
    files = list(tmp_uploads.rglob("*.txt"))
    assert len(files) == 1 and tmp_uploads in files[0].parents
    assert len(files[0].stem) == 32  # 서버가 만든 uuid 파일명


def test_invalid_subject(client):
    signup(client)
    assert upload(client, subject="해킹").status_code == 422


def test_list_filter_and_detail(client):
    signup(client)
    a = upload(client, subject="Python").json()
    upload(client, "b.txt", TXT, "text/plain", subject="RAG/LLM")
    assert len(client.get("/api/v1/documents").json()) == 2
    only = client.get("/api/v1/documents", params={"subject": "Python"}).json()
    assert [d["id"] for d in only] == [a["id"]]
    assert client.get(f"/api/v1/documents/{a['id']}").json()["id"] == a["id"]


def test_user_isolation(client, other):
    signup(client)
    did = upload(client).json()["id"]
    assert other.get("/api/v1/documents").json() == []
    for method, url in [
        ("get", f"/api/v1/documents/{did}"),
        ("get", f"/api/v1/documents/{did}/status"),
        ("delete", f"/api/v1/documents/{did}"),
    ]:
        assert getattr(other, method)(url).status_code == 404
    assert other.get(f"/api/v1/documents/{uuid.uuid4()}").status_code == 404
    assert client.get(f"/api/v1/documents/{did}").status_code == 200  # 원 소유자는 그대로
    with SessionLocal() as db:  # 청크도 소유자 것으로만 저장됨
        owners = {c.user_id for c in db.scalars(select(DocumentChunk))}
        assert len(owners) == 1


def test_delete_removes_chunks(client):
    signup(client)
    doc = upload(client).json()
    with SessionLocal() as db:
        assert db.scalar(select(DocumentChunk)) is not None
    assert client.delete(f"/api/v1/documents/{doc['id']}").status_code == 204
    assert client.get(f"/api/v1/documents/{doc['id']}").status_code == 404
    with SessionLocal() as db:
        assert db.scalar(select(DocumentChunk)) is None


def test_delete_removes_unprocessed_file(client, tmp_uploads, no_pipeline):
    signup(client)
    doc = upload(client).json()
    assert doc["status"] == "processing"
    assert len(list(tmp_uploads.rglob("*.pdf"))) == 1
    assert client.delete(f"/api/v1/documents/{doc['id']}").status_code == 204
    assert not list(tmp_uploads.rglob("*.pdf"))


def test_restart_marks_stuck_documents_failed(client, tmp_uploads, no_pipeline):
    signup(client)
    did = upload(client).json()["id"]
    from app.services.indexing import fail_interrupted_documents

    assert fail_interrupted_documents() == 1
    st = client.get(f"/api/v1/documents/{did}/status").json()
    assert st["status"] == "failed" and "재시작" in st["error_message"] and "다시 시도" in st["error_message"]
    assert len(list(tmp_uploads.rglob("*.pdf"))) == 1  # 원본을 남겨 두어 '다시 시도'로 이어 처리할 수 있다
    assert client.get(f"/api/v1/documents/{did}").json()["can_retry"] is True
    with SessionLocal() as db:
        assert db.get(Document, uuid.UUID(did)).chunk_count == 0
