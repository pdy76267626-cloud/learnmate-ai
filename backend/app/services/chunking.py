"""문단 경계를 우선하는 청킹. 페이지 단위로 나눠 출처(페이지) 메타데이터를 정확히 유지한다."""

import re
from dataclasses import dataclass

_SENTENCE_END = re.compile(r"(?<=[.!?。])\s+|(?<=다\.)\s*")


@dataclass
class Chunk:
    index: int
    page: int | None
    text: str


def _normalize(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t ]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _split_long(unit: str, size: int) -> list[str]:
    """size보다 긴 문단을 문장 단위로, 그래도 길면 글자 수로 자른다."""
    parts, buf = [], ""
    for sent in _SENTENCE_END.split(unit):
        sent = sent.strip()
        if not sent:
            continue
        if len(buf) + len(sent) + 1 <= size:
            buf = f"{buf} {sent}".strip()
            continue
        if buf:
            parts.append(buf)
        while len(sent) > size:
            parts.append(sent[:size])
            sent = sent[size:]
        buf = sent
    if buf:
        parts.append(buf)
    return parts


def _units(text: str, size: int) -> list[str]:
    units: list[str] = []
    for para in re.split(r"\n\s*\n", text):
        para = " ".join(para.split("\n")).strip() if len(para) <= size else para.strip()
        if not para:
            continue
        units.extend(_split_long(para, size) if len(para) > size else [para])
    return units


def chunk_pages(
    pages: list[tuple[int | None, str]], size: int = 900, overlap: int = 150
) -> list[Chunk]:
    if overlap >= size:
        raise ValueError("overlap must be smaller than size")
    chunks: list[Chunk] = []
    for page, raw in pages:
        text = _normalize(raw)
        if not text:
            continue
        current = ""
        pieces: list[str] = []
        for unit in _units(text, size):
            if current and len(current) + len(unit) + 2 > size:
                pieces.append(current)
                tail = current[-overlap:] if overlap else ""
                # 오버랩은 단어 중간에서 시작하지 않도록 첫 공백 이후부터
                if " " in tail:
                    tail = tail.split(" ", 1)[1]
                current = f"{tail}\n\n{unit}" if tail else unit
            else:
                current = f"{current}\n\n{unit}" if current else unit
        if current:
            pieces.append(current)
        for piece in pieces:
            piece = piece.strip()
            if len(piece) >= 20 or (not chunks and piece):
                chunks.append(Chunk(index=len(chunks), page=page, text=piece))
    return chunks
