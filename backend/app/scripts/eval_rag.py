"""RAG 평가: 조각 크기별 검색 적중률, 점수 분포, 추천 설정을 계산한다. (실제 Gemini 사용, DB 불필요)

사용: (backend 폴더, 가상환경 활성화 상태)
  python -m app.scripts.eval_rag                        # 기본 평가 세트(20문항)
  python -m app.scripts.eval_rag --llm                  # + 실제 답변/거절까지 점검 (호출 약 20회, 느림)
  python -m app.scripts.eval_rag --corpus 내자료.txt --questions 내질문.json --sizes 500,900,1400

결과는 화면에 출력되고 eval_report.txt 로도 저장된다. 호출은 임베딩 약 30~60회 + (--llm 시) 답변 20회 정도이며
무료 한도에 걸리면 자동으로 기다렸다 재시도한다.
"""

import argparse
import sys
import time
import uuid
from pathlib import Path

from app.core.config import settings
from app.services import rag_eval as R
from app.services.chunking import chunk_pages
from app.services.embeddings import GeminiEmbedder
from app.services.extraction import ProcessingError
from app.services.llm import GeminiLLM, LLMError
from app.services.retrieval import Hit

DATA = Path(__file__).parent / "eval_data"
LINES: list[str] = []


def out(s: str = "") -> None:
    print(s, flush=True)
    LINES.append(s)


def with_retry(fn, *, tries: int = 5, wait: float = 20.0):
    """무료 한도(429) 대응: 실패하면 기다렸다 다시. 스크립트는 사람이 기다려 주는 도구라 넉넉히 재시도."""
    for i in range(tries):
        try:
            return fn()
        except (ProcessingError, LLMError) as e:
            if i == tries - 1:
                raise
            print(f"  … 한도/일시 오류, {wait:.0f}초 후 재시도 ({i + 1}/{tries - 1}): {e}", flush=True)
            time.sleep(wait)


def fmt_pct(x: float) -> str:
    return f"{x * 100:5.1f}%"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default=str(DATA / "corpus.txt"))
    ap.add_argument("--questions", default=str(DATA / "questions.json"))
    ap.add_argument("--sizes", default="200,300,500,900")
    ap.add_argument("--threshold", type=float, default=None, help="추천값 대신 이 임계값으로 판정/점검 (예: 0.55)")
    ap.add_argument("--llm", action="store_true", help="추천 설정으로 실제 답변/거절까지 점검")
    ap.add_argument("--llm-match", default=None, help="이 글자가 들어간 질문만 점검 (쉼표로 여러 개, 예: GPT-4,Q-러닝)")
    ap.add_argument("--llm-sleep", type=float, default=5.0, help="답변 호출 사이 대기(초)")
    args = ap.parse_args()

    if not settings.gemini_api_key:
        raise SystemExit("backend/.env 에 GEMINI_API_KEY 를 먼저 설정하세요.")
    sizes = [int(s) for s in args.sizes.split(",") if s.strip()]
    text = Path(args.corpus).read_text(encoding="utf-8")
    items = R.load_items(args.questions)
    emb = GeminiEmbedder(settings.gemini_api_key)

    out(f"평가 세트: 질문 {len(items)}개 (답 있음 {sum(i.answerable for i in items)}, 답 없음 {sum(not i.answerable for i in items)})")
    out(f"자료: {args.corpus} ({len(text)}자) · 임베딩 모델: {settings.embedding_model}")
    out()

    print("질문 임베딩 중…", flush=True)
    qvecs = []
    for it in items:
        qvecs.append(with_retry(lambda q=it.q: emb.embed_query(q)))
        time.sleep(0.6)

    results: list[R.ConfigResult] = []
    for size in sizes:
        overlap = round(size / 6)
        chunks = chunk_pages([(None, text)], size, overlap)
        print(f"조각 크기 {size}: {len(chunks)}조각 임베딩 중…", flush=True)
        vecs = with_retry(lambda c=chunks: emb.embed_documents([x.text for x in c]))
        results.append(R.evaluate(items, qvecs, [c.text for c in chunks], vecs, size, overlap))
        time.sleep(1)

    out("== 조각 크기별 검색 적중률 (정답 문구가 상위 k개 조각 안에 있는 비율) ==")
    out(f"{'크기':>6} {'오버랩':>6} {'조각수':>6} {'top1':>8} {'top3':>8} {'top5':>8} {'MRR':>6}")
    for r in results:
        mark = "  ← 현재 기본값" if r.size == settings.chunk_size else ""
        if r.chunk_count < 6:
            mark += "  (조각이 적어 top3·top5는 참고 불가)"
        out(f"{r.size:>6} {r.overlap:>6} {r.chunk_count:>6} {fmt_pct(r.hit_rate(1)):>8} {fmt_pct(r.hit_rate(3)):>8} "
            f"{fmt_pct(r.hit_rate(5)):>8} {r.mrr():>6.2f}{mark}")
    out("※ 기본 평가 자료는 짧은(약 2천 자) 샘플이라 '조각 크기' 결과는 참고용입니다. 실제 PDF로 정하려면 --corpus 로 내 자료(.txt)와 --questions 를 지정하세요.")
    out("   임계값(RELEVANCE_THRESHOLD)은 자료 길이와 덜 상관있어 샘플 결과를 비교적 믿을 만합니다.")
    out()

    best = R.pick_best(results, settings.chunk_size)
    adv = R.recommend_threshold(best.top1_scores(True), best.top1_scores(False))
    if args.threshold is not None:
        adv.threshold = args.threshold
        out(f"(--threshold 지정: 추천값 대신 {args.threshold} 로 판정합니다)")
    out(f"== 추천 설정 (크기 {best.size}) ==")
    out(f"답 있는 질문의 1위 점수: 최소 {adv.min_answerable:.3f} / 답 없는 질문의 1위 점수: 최대 {adv.max_unanswerable:.3f}")
    if adv.separable:
        out("→ 두 그룹이 점수로 깔끔하게 갈립니다.")
    else:
        out("→ 두 그룹의 점수가 겹칩니다. 임계값만으로는 완벽히 못 가르므로 2단계(모델 판정)가 함께 필요합니다.")
    out()
    out("backend/.env 에 아래 값을 넣고 백엔드를 재시작하세요:")
    out(f"CHUNK_SIZE={best.size}")
    out(f"CHUNK_OVERLAP={best.overlap}")
    out(f"RELEVANCE_THRESHOLD={adv.threshold}")
    out("(조각 크기를 바꾸면 이미 올린 자료는 예전 크기로 남아 있으므로, 새 크기를 쓰려면 다시 업로드해야 합니다.)")
    out()

    out(f"== 질문별 결과 (크기 {best.size}, 임계값 {adv.threshold}) ==")
    for r in best.results:
        it = r.item
        if it.answerable:
            hit = f"{r.first_hit_rank}위에서 찾음" if r.first_hit_rank else "못 찾음 ✗"
            verdict = "통과" if r.top1_score >= adv.threshold else "임계값 미달(거절됨) ✗"
            out(f"[답 있음] 1위 {r.top1_score:.3f} · {hit} · {verdict} · {it.q}")
        else:
            verdict = "거절됨" if r.top1_score < adv.threshold else "통과해 버림(모델이 거를 차례) ✗"
            out(f"[답 없음] 1위 {r.top1_score:.3f} · {verdict} · {it.q}")
    missed = [r for r in best.answerable() if not r.first_hit_rank or r.first_hit_rank > 3]
    if missed:
        out()
        out("상위 3개에서도 못 찾은 질문(조각 크기·질문 표현을 점검할 후보):")
        for r in missed:
            out(f"- {r.item.q}  (정답 문구: {r.item.gold})")

    if args.llm:
        run_llm(best, adv.threshold, args.llm_sleep, args.llm_match)

    Path("eval_report.txt").write_text("\n".join(LINES) + "\n", encoding="utf-8")
    print("\n(전체 결과를 eval_report.txt 에도 저장했습니다.)")


def run_llm(best: R.ConfigResult, threshold: float, sleep_s: float, match: str | None = None) -> None:
    """검색 상위 top-k 조각을 그대로 모델에 주고, 답변 가능/불가 판정이 기대와 맞는지 본다.
    (임계값 미달 질문은 앱과 똑같이 모델을 부르지 않고 거절 처리한다.)"""
    out()
    out("== 실제 답변 점검 (--llm) ==")
    llm = GeminiLLM(settings.gemini_api_key)
    ok = 0
    keys = [k.strip() for k in match.split(",") if k.strip()] if match else []
    total = 0
    for r in best.results:
        it = r.item
        if keys and not any(k in it.q for k in keys):
            continue
        total += 1
        relevant = [(t, s) for t, s in r.top[: settings.search_top_k] if s >= threshold]
        if not relevant:
            got, answer, srcs = False, "(임계값 미달 → 모델 호출 없이 거절)", []
        else:
            hits = [Hit(uuid.uuid4(), uuid.uuid4(), "평가자료", None, t, s) for t, s in relevant]
            try:
                res = with_retry(lambda h=hits, q=it.q: llm.answer(q, h))
            except LLMError as e:
                out(f"[오류] {it.q} → {e}")
                continue
            valid = [n for n in res.used_sources if 1 <= n <= len(hits)]
            got = res.answerable and bool(valid) and bool(res.answer.strip())
            answer, srcs = res.answer.strip().replace("\n", " "), valid
            if not got:
                answer = "(모델이 '자료에 근거 없음'으로 판단 → 거절) " + answer
            time.sleep(sleep_s)
        good = got == it.answerable
        ok += good
        out(f"[{'OK' if good else '불일치 ✗'}] 기대={'답함' if it.answerable else '거절'} 실제={'답함' if got else '거절'} · {it.q}")
        out(f"      {answer[:110]}{' (출처 ' + str(srcs) + ')' if srcs else ''}")
    out(f"\n판정 일치: {ok}/{total}  (오류로 건너뛴 질문은 포함되지 않음 · 답 내용이 맞는지는 위 답변을 직접 읽고 확인하세요)")


if __name__ == "__main__":
    main()
