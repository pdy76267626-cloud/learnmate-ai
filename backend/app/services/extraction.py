"""파일에서 (페이지 번호, 텍스트) 목록을 추출한다."""

from pathlib import Path

import pymupdf

from app.core.config import settings


class ProcessingError(Exception):
    """사용자에게 그대로 보여줄 수 있는 처리 실패 사유. 같은 파일로 다시 해도 소용없는 경우(스캔본·분량 초과 등)."""


class RetryableError(ProcessingError):
    """시간이 지나거나 설정을 고치면 같은 파일로 다시 처리할 수 있는 실패(AI 호출 한도·일시 오류·키 미설정 등)."""


def extract_pages(path: str | Path, file_type: str) -> list[tuple[int | None, str]]:
    if file_type == "pdf":
        return _extract_pdf(path)
    if file_type == "txt":
        return _extract_txt(path)
    raise ProcessingError("지원하지 않는 파일 형식입니다.")


def _extract_pdf(path: str | Path) -> list[tuple[int | None, str]]:
    try:
        doc = pymupdf.open(path)
    except Exception as e:
        raise ProcessingError("PDF 파일을 열 수 없습니다. 손상된 파일일 수 있습니다.") from e
    with doc:
        if doc.needs_pass:
            raise ProcessingError("암호가 걸린 PDF는 처리할 수 없습니다.")
        if doc.page_count > settings.max_pages:
            raise ProcessingError(
                f"페이지가 너무 많습니다. {settings.max_pages}페이지 이하만 지원합니다."
            )
        pages = []
        for i, page in enumerate(doc, start=1):
            text = page.get_text("text").strip()
            if text:
                pages.append((i, text))
    if not pages:
        raise ProcessingError(
            "텍스트를 추출할 수 없습니다. 스캔본(이미지) PDF는 아직 지원하지 않습니다."
        )
    return pages


def _extract_txt(path: str | Path) -> list[tuple[int | None, str]]:
    raw = Path(path).read_bytes()
    for enc in ("utf-8-sig", "cp949"):  # 한글 윈도우 메모장 저장본(cp949) 대응
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ProcessingError("텍스트 인코딩을 인식할 수 없습니다. UTF-8로 저장해 다시 올려주세요.")
    text = text.strip()
    if not text:
        raise ProcessingError("파일에 내용이 없습니다.")
    return [(None, text)]
