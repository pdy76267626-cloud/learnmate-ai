import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import settings
from app.database.session import SessionLocal
from app.main import app
from app.models import Document, DocumentChunk
from tests.conftest import signup

PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"
TXT = "RAG는 검색 증강 생성입니다.".encode()


@pytest.fixture(autouse=True)
def tmp_uploads(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))
    return tmp_path / "uploads"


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


def test_upload_pdf_and_txt(client, tmp_uploads):
    signup(client)
    r = upload(client)
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "processing" and body["file_type"] == "pdf"
    assert body["title"] == "a.pdf" and body["subject"] == "RAG/LLM"
    assert "file_path" not in body  # 서버 경로 노출 금지
    assert upload(client, "n.txt", TXT, "text/plain").status_code == 201
    saved = list(tmp_uploads.rglob("*.*"))
    assert len(saved) == 2
    assert all(len(p.stem) == 32 for p in saved)  # 서버가 만든 uuid 파일명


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


def test_path_traversal_filename_is_sanitized(client, tmp_uploads):
    signup(client)
    r = upload(client, "../../etc/evil.txt", TXT, "text/plain")
    assert r.status_code == 201
    assert r.json()["title"] == "evil.txt"
    assert all(tmp_uploads in p.parents for p in tmp_uploads.rglob("*.txt"))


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
    st = client.get(f"/api/v1/documents/{a['id']}/status").json()
    assert st["status"] == "processing" and st["chunk_count"] == 0


def test_user_isolation(client, other):
    signup(client)
    doc = upload(client).json()
    did = doc["id"]
    # 목록에서 보이지 않음
    assert other.get("/api/v1/documents").json() == []
    # 상세/상태/삭제 모두 404 (존재 여부도 숨김)
    for method, url in [
        ("get", f"/api/v1/documents/{did}"),
        ("get", f"/api/v1/documents/{did}/status"),
        ("delete", f"/api/v1/documents/{did}"),
    ]:
        assert getattr(other, method)(url).status_code == 404
    assert other.get(f"/api/v1/documents/{uuid.uuid4()}").status_code == 404
    # 원 소유자 데이터는 그대로
    assert client.get(f"/api/v1/documents/{did}").status_code == 200


def test_delete_cleans_file_and_chunks(client, tmp_uploads):
    signup(client)
    doc = upload(client).json()
    with SessionLocal() as db:
        d = db.scalar(select(Document))
        db.add(
            DocumentChunk(
                user_id=d.user_id,
                document_id=d.id,
                chunk_index=0,
                page=1,
                content="x",
                embedding=[0.0] * settings.embedding_dim,
            )
        )
        db.commit()
    assert len(list(tmp_uploads.rglob("*.pdf"))) == 1

    assert client.delete(f"/api/v1/documents/{doc['id']}").status_code == 204
    assert client.get(f"/api/v1/documents/{doc['id']}").status_code == 404
    assert not list(tmp_uploads.rglob("*.pdf"))
    with SessionLocal() as db:
        assert db.scalar(select(DocumentChunk)) is None
