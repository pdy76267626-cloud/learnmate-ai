"""RAG 검색 품질 평가용 순수 계산 로직 (DB·네트워크 없음).

정답 판정: 질문마다 '정답 문구(gold)'를 두고, 검색된 조각 안에 그 문구가 들어 있으면 적중(hit)으로 본다.
조각 크기를 바꿔도 같은 기준으로 비교할 수 있다.
"""

import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

KS = (1, 3, 5)


@dataclass
class EvalItem:
    q: str
    gold: str | None
    answerable: bool


def load_items(path: str | Path) -> list[EvalItem]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    items = [EvalItem(q=r["q"], gold=r.get("gold"), answerable=bool(r["answerable"])) for r in raw]
    for it in items:
        if it.answerable and not it.gold:
            raise ValueError(f"답이 있는 질문에는 gold(정답 문구)가 필요합니다: {it.q}")
    return items


def _squash(s: str) -> str:
    return re.sub(r"\s+", "", s)


def contains_gold(chunk_text: str, gold: str) -> bool:
    return _squash(gold) in _squash(chunk_text)


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


def rank_chunks(qvec: list[float], chunk_vecs: list[list[float]]) -> list[tuple[int, float]]:
    scored = [(i, cosine(qvec, v)) for i, v in enumerate(chunk_vecs)]
    return sorted(scored, key=lambda t: -t[1])


@dataclass
class QuestionResult:
    item: EvalItem
    top1_score: float
    first_hit_rank: int | None  # 1부터. 답 없는 질문/못 찾으면 None
    top: list[tuple[str, float]]  # 상위 최대 5개 (조각 본문, 점수)


@dataclass
class ConfigResult:
    size: int
    overlap: int
    chunk_count: int
    results: list[QuestionResult] = field(default_factory=list)

    def answerable(self) -> list[QuestionResult]:
        return [r for r in self.results if r.item.answerable]

    def hit_rate(self, k: int) -> float:
        a = self.answerable()
        return sum(1 for r in a if r.first_hit_rank and r.first_hit_rank <= k) / len(a) if a else 0.0

    def mrr(self) -> float:
        a = self.answerable()
        return sum(1 / r.first_hit_rank for r in a if r.first_hit_rank) / len(a) if a else 0.0

    def top1_scores(self, answerable: bool) -> list[float]:
        return [r.top1_score for r in self.results if r.item.answerable == answerable]


def evaluate(
    items: list[EvalItem],
    qvecs: list[list[float]],
    chunk_texts: list[str],
    chunk_vecs: list[list[float]],
    size: int,
    overlap: int,
) -> ConfigResult:
    out = ConfigResult(size=size, overlap=overlap, chunk_count=len(chunk_texts))
    for it, qv in zip(items, qvecs):
        ranked = rank_chunks(qv, chunk_vecs)
        rank = None
        if it.answerable and it.gold:
            for pos, (idx, _) in enumerate(ranked, start=1):
                if contains_gold(chunk_texts[idx], it.gold):
                    rank = pos
                    break
        top_score = ranked[0][1]
        top = [(chunk_texts[i], round(sc, 4)) for i, sc in ranked[:5]]
        out.results.append(QuestionResult(it, round(top_score, 4), rank, top))
    return out


@dataclass
class ThresholdAdvice:
    threshold: float
    accuracy: float
    max_unanswerable: float | None
    min_answerable: float | None
    separable: bool


def recommend_threshold(answerable: list[float], unanswerable: list[float]) -> ThresholdAdvice:
    """top1 점수 >= 임계값이면 '답 있음'으로 판정할 때 정확도가 가장 높은 값을 고른다.
    동률이면 낮은 쪽(답을 더 많이 허용)을 택한다. 2단계 판정에서 LLM이 한 번 더 거르기 때문이다."""
    scores = sorted(set(answerable) | set(unanswerable))
    if not scores:
        raise ValueError("점수가 없습니다")
    cands = [scores[0] - 0.01] + [(a + b) / 2 for a, b in zip(scores, scores[1:])] + [scores[-1] + 0.01]
    n = len(answerable) + len(unanswerable)

    def acc(t: float) -> float:
        ok = sum(s >= t for s in answerable) + sum(s < t for s in unanswerable)
        return ok / n

    best = max(cands, key=lambda t: (round(acc(t), 6), -t))
    max_u = max(unanswerable) if unanswerable else None
    min_a = min(answerable) if answerable else None
    return ThresholdAdvice(
        threshold=round(best, 2),
        accuracy=acc(round(best, 2)),
        max_unanswerable=max_u,
        min_answerable=min_a,
        separable=bool(max_u is not None and min_a is not None and min_a > max_u),
    )


def pick_best(results: list[ConfigResult], default_size: int) -> ConfigResult:
    """hit@1 → hit@3 → MRR 순으로 비교, 동률이면 현재 기본 크기에 가까운 쪽.
    (조각이 적으면 hit@3 이 저절로 100%가 되므로 hit@1 을 가장 먼저 본다.)"""
    return max(
        results,
        key=lambda r: (round(r.hit_rate(1), 6), round(r.hit_rate(3), 6), round(r.mrr(), 6), -abs(r.size - default_size)),
    )
