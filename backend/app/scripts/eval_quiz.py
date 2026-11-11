"""AI 문제 품질 평가: 실제 Gemini 로 '요약→핵심 개념→문제 생성→검증'을 앱과 똑같이 돌리고 보고서를 만든다. (DB 불필요)

사용: (backend 폴더, 가상환경 활성화 상태)
  python -m app.scripts.eval_quiz                     # 샘플 자료로 8문항, 보통 난이도
  python -m app.scripts.eval_quiz --count 10 --difficulty hard
  python -m app.scripts.eval_quiz --corpus 내자료.txt --no-solve   # 풀이 재검증 생략(호출 1회 절약)

호출은 보통 3회(요약 1, 문제 생성 1, 풀이 재검증 1). 결과는 화면과 quiz_eval_report.txt 에 저장된다.
"""

import argparse
import random
import time
import uuid
from pathlib import Path

from app.core.config import settings
from app.services import llm as llm_mod
from app.services import quiz_eval as E
from app.services import quiz_service as Q
from app.services.chunking import chunk_pages
from app.services.llm import LLMError, build_quiz_content
from app.services.summarizer import summarize_document

DATA = Path(__file__).parent / "eval_data"
LINES: list[str] = []


def out(s: str = "") -> None:
    print(s, flush=True)
    LINES.append(s)


def with_retry(fn, *, tries: int = 5, wait: float = 20.0):
    for i in range(tries):
        try:
            return fn()
        except LLMError as e:
            if i == tries - 1:
                raise
            print(f"  … 한도/일시 오류, {wait:.0f}초 후 재시도 ({i + 1}/{tries - 1}): {e}", flush=True)
            time.sleep(wait)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default=str(DATA / "corpus.txt"))
    ap.add_argument("--count", type=int, default=8)
    ap.add_argument("--difficulty", choices=["easy", "medium", "hard"], default="medium")
    ap.add_argument("--no-solve", action="store_true", help="풀이 재검증 생략")
    args = ap.parse_args()
    if not settings.gemini_api_key:
        raise SystemExit("backend/.env 에 GEMINI_API_KEY 를 먼저 설정하세요.")

    text = Path(args.corpus).read_text(encoding="utf-8")
    llm = llm_mod.get_llm()
    chunks = chunk_pages([(None, text)], settings.chunk_size, settings.chunk_overlap)
    texts = [c.text for c in chunks]
    out(f"모델: {settings.chat_model} · 자료 {len(text)}자 ({len(chunks)}조각) · 요청: {args.count}문항, 난이도 {args.difficulty}")

    print("1/3 요약·핵심 개념 만드는 중…", flush=True)
    summary, concepts = with_retry(lambda: summarize_document(llm, texts))
    out(f"핵심 개념({len(concepts)}): {', '.join(concepts)}")
    out()

    sources = Q.select_sources([Q.Source(uuid.uuid4(), t) for t in texts], settings.quiz_source_chars)
    print("2/3 문제 만드는 중…", flush=True)
    time.sleep(2)
    content = build_quiz_content(args.count, args.difficulty, concepts, [s.text for s in sources])
    raw = with_retry(lambda: llm.generate_quiz(content))
    drops: list[str] = []
    valid = Q.validate_questions(raw.questions, concepts, sources, args.count, random.Random(), drops)
    need = Q.required_count(args.count)
    out(f"AI가 만든 문제 {len(raw.questions)}개 → 조건 통과 {len(valid)}개 (앱 저장 기준: {need}개 이상이어야 성공 → {'성공' if len(valid) >= need else '실패'})")
    for d in drops:
        out(f"  - 버려진 문제: {d}")
    if not valid:
        raise SystemExit("통과한 문제가 없어 더 점검할 수 없습니다.")

    solved = None
    if not args.no_solve:
        print("3/3 풀이 재검증 중…", flush=True)
        time.sleep(2)
        solved = with_retry(
            lambda: llm._generate(E.build_solver_content(valid, sources), E.SOLVER_PROMPT, E.SolveResult)
        )
    checks = E.check_questions(valid, sources, solved)
    raw_idx = [q.answer_index for q in raw.questions if isinstance(q.answer_index, int)]
    out()
    out("== 요약 지표 ==")
    for k, v in E.summarize_metrics(raw_idx, checks).items():
        out(f"{k}: {v}")

    by_chunk = {s.chunk_id: s.text for s in sources}
    out()
    out("== 문제별 상세 (✔ = 출제 정답) ==")
    for n, (q, c) in enumerate(zip(valid, checks), start=1):
        out(f"\n[{n}] ({q.concept}) {q.text}")
        for j, o in enumerate(q.options):
            out(f"   {'✔' if j == q.answer else ' '} {j + 1}. {o}")
        out(f"   해설: {q.explanation}")
        out(f"   근거 조각: {by_chunk.get(q.chunk_id, '')[:160].replace(chr(10), ' ')}")
        if solved is not None:
            out(f"   풀이자 선택: {c.solver_choice}번 ({'일치' if c.solver_agrees else '불일치'})")
        for f in c.flags:
            out(f"   ⚠ {f}")

    Path("quiz_eval_report.txt").write_text("\n".join(LINES) + "\n", encoding="utf-8")
    print("\n(전체 결과를 quiz_eval_report.txt 에도 저장했습니다. 이 파일을 보내 주세요.)")


if __name__ == "__main__":
    main()
