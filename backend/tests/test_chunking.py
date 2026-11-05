import pytest

from app.services.chunking import chunk_pages


def test_short_text_single_chunk_keeps_page():
    chunks = chunk_pages([(3, "RAG는 검색 증강 생성입니다. 외부 지식을 활용합니다.")])
    assert len(chunks) == 1
    assert chunks[0].page == 3 and chunks[0].index == 0


def test_pages_are_never_mixed_and_indexes_are_sequential():
    long = "\n\n".join(f"문단 {i}번입니다. " + "내용 " * 40 for i in range(12))
    chunks = chunk_pages([(1, long), (2, long)], size=500, overlap=80)
    assert [c.index for c in chunks] == list(range(len(chunks)))
    assert {c.page for c in chunks} == {1, 2}
    pages = [c.page for c in chunks]
    assert pages == sorted(pages)  # 1페이지 청크가 모두 끝난 뒤 2페이지


def test_size_limit_respected():
    text = "\n\n".join("가나다라마바사 " * 30 for _ in range(30))
    chunks = chunk_pages([(1, text)], size=600, overlap=100)
    assert len(chunks) > 3
    # 오버랩 포함해도 size + overlap + 구분자 이내
    assert all(len(c.text) <= 600 + 100 + 2 for c in chunks)


def test_overlap_shares_text_between_adjacent_chunks():
    text = "\n\n".join(f"문단{i} " + "단어 " * 60 for i in range(10))
    chunks = chunk_pages([(1, text)], size=500, overlap=100)
    assert len(chunks) >= 2
    for prev, nxt in zip(chunks, chunks[1:]):
        tail = prev.text[-60:]
        assert tail.split()[-1] in nxt.text[:200]


def test_very_long_unbroken_text_is_hard_split():
    chunks = chunk_pages([(None, "가" * 5000)], size=900, overlap=100)
    assert len(chunks) >= 5
    assert sum(len(c.text) for c in chunks) >= 5000


def test_long_paragraph_split_by_sentences():
    text = " ".join(f"이것은 {i}번째 문장입니다." for i in range(200))
    chunks = chunk_pages([(1, text)], size=400, overlap=50)
    assert len(chunks) > 3
    assert all(len(c.text) <= 400 + 50 + 2 for c in chunks)


def test_blank_and_tiny_content_dropped():
    assert chunk_pages([(1, "   \n\n  "), (2, "")]) == []
    chunks = chunk_pages([(1, "충분히 긴 첫 번째 페이지 내용입니다. 여러 문장이 있습니다."), (2, "끝")])
    assert [c.page for c in chunks] == [1]  # 20자 미만 조각은 버림


def test_whitespace_normalized():
    chunks = chunk_pages([(1, "A  B\t\tC\r\n\r\n\r\n\r\nD 이어지는 충분히 긴 문장을 넣습니다 하나 둘 셋")])
    assert "  " not in chunks[0].text and "\r" not in chunks[0].text


def test_invalid_overlap():
    with pytest.raises(ValueError):
        chunk_pages([(1, "x" * 100)], size=100, overlap=100)
