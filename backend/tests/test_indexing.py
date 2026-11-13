import uuid

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.database.session import SessionLocal
from app.models import Document, DocumentChunk
from app.services import embeddings
from app.services.indexing import process_document
from tests.conftest import make_pdf, signup

REAL_GET_EMBEDDER = embeddings.get_embedder  # fake_embedder 픽스처가 덮어쓰기 전의 원본


@pytest.fixture(autouse=True)
def tmp_uploads(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))
    return tmp_path / "uploads"


def upload(c, name, data, mime):
    r = c.post(
        "/api/v1/documents/upload", files={"file": (name, data, mime)}, data={"subject": "기타"}
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def status_of(c, did):
    return c.get(f"/api/v1/documents/{did}/status").json()


def chunks_of(did):
    with SessionLocal() as db:
        return list(
            db.scalars(
                select(DocumentChunk)
                .where(DocumentChunk.document_id == uuid.UUID(did))
                .order_by(DocumentChunk.chunk_index)
            )
        )


def assert_failed_cleanly(c, did, tmp_uploads, contains, *, retryable=False):
    """실패 상태 + 조각 없음. 다시 해도 소용없는 실패는 원본을 지우고, 재시도할 수 있는 실패는 원본을 남긴다."""
    st = status_of(c, did)
    assert st["status"] == "failed" and st["chunk_count"] == 0
    assert contains in st["error_message"]
    assert chunks_of(did) == []
    assert bool(list(tmp_uploads.rglob("*.*"))) == retryable
    assert c.get(f"/api/v1/documents/{did}").json()["can_retry"] is retryable


def test_multipage_pdf_keeps_page_numbers_and_owner(client):
    signup(client)
    pdf = make_pdf(["첫 페이지 내용입니다. 벡터 데이터베이스를 설명합니다.", "둘째 페이지 내용입니다. 임베딩을 설명합니다."])
    did = upload(client, "m.pdf", pdf, "application/pdf")
    chunks = chunks_of(did)
    assert [c.page for c in chunks] == [1, 2]
    assert "벡터" in chunks[0].content and "임베딩" in chunks[1].content
    assert all(len(c.embedding) == settings.embedding_dim for c in chunks)
    with SessionLocal() as db:
        doc = db.get(Document, uuid.UUID(did))
        assert doc.chunk_count == 2 and all(c.user_id == doc.user_id for c in chunks)


def test_scanned_pdf_fails_with_clear_message(client, tmp_uploads):
    signup(client)
    did = upload(client, "scan.pdf", make_pdf(["", ""]), "application/pdf")
    assert_failed_cleanly(client, did, tmp_uploads, "스캔본")


def test_corrupt_pdf_fails(client, tmp_uploads):
    signup(client)
    did = upload(client, "bad.pdf", b"%PDF-1.4 this is not really a pdf", "application/pdf")
    st = status_of(client, did)
    assert st["status"] == "failed" and st["error_message"]
    assert not list(tmp_uploads.rglob("*.*"))


def test_cp949_text_file_is_decoded(client):
    signup(client)
    raw = "한글 윈도우 메모장으로 저장한 파일입니다. 인코딩이 cp949여도 읽혀야 합니다.".encode("cp949")
    did = upload(client, "k.txt", raw, "text/plain")
    assert status_of(client, did)["status"] == "completed"
    assert "메모장" in chunks_of(did)[0].content


def test_undecodable_text_fails(client, tmp_uploads):
    signup(client)
    did = upload(client, "x.txt", b"\xff\xfe\xfd\xfc valid? \x81", "text/plain")
    st = status_of(client, did)
    assert st["status"] == "failed"


def test_whitespace_only_text_fails(client, tmp_uploads):
    signup(client)
    did = upload(client, "w.txt", b"   \n\n  \t ", "text/plain")
    assert_failed_cleanly(client, did, tmp_uploads, "내용이 없습니다")


def test_too_many_pages(client, tmp_uploads, monkeypatch):
    signup(client)
    monkeypatch.setattr(settings, "max_pages", 1)
    pdf = make_pdf(["첫 페이지 내용 충분히 길게 작성합니다", "둘째 페이지 내용 충분히 길게 작성합니다"])
    did = upload(client, "p.pdf", pdf, "application/pdf")
    assert_failed_cleanly(client, did, tmp_uploads, "페이지가 너무 많습니다")


def test_too_many_chunks_never_calls_embedding_api(client, tmp_uploads, monkeypatch, fake_embedder):
    signup(client)
    monkeypatch.setattr(settings, "max_chunks_per_doc", 2)
    big = "\n\n".join(f"문단 {i}번 " + "내용입니다 " * 40 for i in range(30))
    did = upload(client, "big.txt", big.encode(), "text/plain")
    assert_failed_cleanly(client, did, tmp_uploads, "너무 깁니다")
    assert fake_embedder.calls == []  # 한도 초과 문서는 무료 호출량을 쓰지 않는다


def test_missing_api_key_fails_with_clear_message(client, tmp_uploads, monkeypatch):
    signup(client)
    monkeypatch.setattr("app.services.embeddings.get_embedder", REAL_GET_EMBEDDER)
    monkeypatch.setattr(settings, "gemini_api_key", "")
    did = upload(client, "a.txt", "충분히 긴 내용의 텍스트 파일입니다 하나둘셋".encode(), "text/plain")
    assert_failed_cleanly(client, did, tmp_uploads, "AI 키", retryable=True)  # 키를 설정하면 다시 처리 가능


def test_unexpected_error_hides_internal_details(client, tmp_uploads, monkeypatch):
    signup(client)

    class Boom:
        def embed_documents(self, texts):
            raise RuntimeError("secret-internal-detail api_key=XYZ")

    monkeypatch.setattr("app.services.embeddings.get_embedder", lambda: Boom())
    did = upload(client, "a.txt", "충분히 긴 내용의 텍스트 파일입니다 하나둘셋".encode(), "text/plain")
    st = status_of(client, did)
    assert st["status"] == "failed"
    assert "secret" not in st["error_message"] and "XYZ" not in st["error_message"]
    assert chunks_of(did) == []
    assert len(list(tmp_uploads.rglob("*.*"))) == 1  # 일시적 오류일 수 있어 원본을 남겨 '다시 시도'를 허용
    assert client.get(f"/api/v1/documents/{did}").json()["can_retry"] is True


def test_document_deleted_during_processing_is_handled(client, tmp_uploads, monkeypatch):
    signup(client)
    monkeypatch.setattr("app.api.documents.process_document", lambda _id: None)
    did = upload(client, "a.txt", "충분히 긴 내용의 텍스트 파일입니다 하나둘셋".encode(), "text/plain")

    class DeletesWhileEmbedding:
        def embed_documents(self, texts):
            assert client.delete(f"/api/v1/documents/{did}").status_code == 204
            return [[0.1] * settings.embedding_dim for _ in texts]

    monkeypatch.setattr("app.services.embeddings.get_embedder", lambda: DeletesWhileEmbedding())
    process_document(uuid.UUID(did))  # 예외 없이 끝나야 함
    assert client.get(f"/api/v1/documents/{did}").status_code == 404
    assert chunks_of(did) == []
    assert not list(tmp_uploads.rglob("*.*"))


def test_unknown_document_id_is_noop():
    process_document(uuid.uuid4())
