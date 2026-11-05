"""문서 업로드 검증·저장·삭제 로직. (텍스트 추출/임베딩은 Day 3에서 process_document에 추가)"""

import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Document

ALLOWED = {
    # 확장자: (허용 MIME, 매직 바이트 검사 함수)
    "pdf": ({"application/pdf"}, lambda head: head.startswith(b"%PDF-")),
    "txt": ({"text/plain"}, lambda head: b"\x00" not in head),
}
_CHUNK = 1024 * 1024


def _upload_root() -> Path:
    root = Path(settings.upload_dir)
    root.mkdir(parents=True, exist_ok=True)
    return root


def _clean_title(filename: str | None) -> str:
    name = Path((filename or "").replace("\\", "/")).name.strip()
    return name[:255] or "untitled"


async def save_upload(file: UploadFile, user_id: uuid.UUID) -> tuple[Path, str]:
    """검증 후 서버가 만든 안전한 파일명으로 저장. (경로, 확장자) 반환."""
    title = _clean_title(file.filename)
    ext = title.rsplit(".", 1)[-1].lower() if "." in title else ""
    if ext not in ALLOWED:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "PDF 또는 TXT 파일만 업로드할 수 있습니다.")

    mimes, magic_ok = ALLOWED[ext]
    mime = (file.content_type or "").split(";")[0].strip().lower()
    if mime not in mimes:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "파일 형식(MIME)이 올바르지 않습니다.")

    user_dir = _upload_root() / str(user_id)
    user_dir.mkdir(parents=True, exist_ok=True)
    dest = user_dir / f"{uuid.uuid4().hex}.{ext}"

    limit = settings.max_upload_mb * 1024 * 1024
    size = 0
    head = b""
    try:
        with dest.open("wb") as out:
            while chunk := await file.read(_CHUNK):
                if not head:
                    head = chunk[:8192]
                size += len(chunk)
                if size > limit:
                    raise HTTPException(
                        status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        f"파일 크기는 {settings.max_upload_mb}MB 이하여야 합니다.",
                    )
                out.write(chunk)
        if size == 0:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "빈 파일입니다.")
        if not magic_ok(head):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "파일 내용이 확장자와 일치하지 않습니다.")
    except BaseException:
        dest.unlink(missing_ok=True)
        raise
    return dest, ext


def get_owned_document(db: Session, user_id: uuid.UUID, document_id: uuid.UUID) -> Document:
    """다른 사용자의 문서는 존재 여부도 알 수 없도록 404로 통일."""
    doc = db.scalar(
        select(Document).where(Document.id == document_id, Document.user_id == user_id)
    )
    if doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "문서를 찾을 수 없습니다.")
    return doc


def remove_file(path: str | None) -> None:
    if path:
        Path(path).unlink(missing_ok=True)
