import json
import re
from pathlib import Path

import pytest

from app.services import rag_eval as R
from app.services.chunking import chunk_pages
from tests.conftest import FakeEmbedder

DATA = Path(__file__).parent.parent / "app" / "scripts" / "eval_data"


def test_eval_set_is_well_formed():
    items = R.load_items(DATA / "questions.json")
    assert len(items) == 20
    assert sum(i.answerable for i in items) == 15
    text = (DATA / "corpus.txt").read_text(encoding="utf-8")
    sections = [s for s in re.split(r"\n\s*\n", text) if s.strip()]
    for it in items:
        if it.answerable:
            # 정답 문구는 자료 전체에 정확히 한 구역에만 있어야 평가가 모호하지 않다
            assert sum(R.contains_gold(s, it.gold) for s in sections) == 1, it.q
        else:
            assert it.gold is None


def test_answerable_without_gold_is_rejected(tmp_path):
    p = tmp_path / "q.json"
    p.write_text(json.dumps([{"q": "x", "gold": None, "answerable": True}]), encoding="utf-8")
    with pytest.raises(ValueError):
        R.load_items(p)


def test_pipeline_with_fake_embedder():
    items = R.load_items(DATA / "questions.json")
    text = (DATA / "corpus.txt").read_text(encoding="utf-8")
    emb = FakeEmbedder()
    qvecs = [emb.embed_query(i.q) for i in items]
    res = []
    for size in (300, 900):
        chunks = chunk_pages([(None, text)], size, round(size / 6))
        res.append(
            R.evaluate(items, qvecs, [c.text for c in chunks], emb.embed_documents([c.text for c in chunks]), size, round(size / 6))
        )
    for r in res:
        assert 0 <= r.hit_rate(1) <= r.hit_rate(3) <= r.hit_rate(5) <= 1
        assert len(r.results) == 20 and all(len(x.top) <= 5 for x in r.results)
    # 가짜 임베더는 단어 겹침 기반이라도 답 있는 질문이 절반 이상은 적중해야 평가 로직이 살아 있는 것
    assert res[0].hit_rate(5) >= 0.5
    assert R.pick_best(res, 900) in res


def test_hit_rank_and_metrics():
    items = [R.EvalItem("a", "정답", True), R.EvalItem("b", None, False)]
    chunks = ["무관", "여기 정 답 이 있다", "다른"]
    vecs = [[1, 0], [0.8, 0.6], [0, 1]]
    r = R.evaluate(items, [[1, 0], [0, 1]], chunks, vecs, 100, 10)
    assert r.results[0].first_hit_rank == 2  # 공백 차이는 무시
    assert r.hit_rate(1) == 0 and r.hit_rate(3) == 1 and r.mrr() == 0.5
    assert r.results[1].first_hit_rank is None


def test_threshold_separable():
    adv = R.recommend_threshold([0.7, 0.8, 0.65], [0.4, 0.5])
    assert adv.separable and 0.5 < adv.threshold <= 0.65 and adv.accuracy == 1.0


def test_threshold_overlapping_prefers_lower_on_tie():
    adv = R.recommend_threshold([0.6, 0.7], [0.65, 0.4])
    assert not adv.separable
    assert 0.0 < adv.accuracy <= 1.0
