"""AI 학습 조언: SQL로 계산한 통계를 LLM에 주고 해석·조언만 받는다. 결과는 사용자당 1건 저장."""

import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.ratelimit import check_ai_rate_limit
from app.models import StudyAdvice
from app.schemas.analytics import AdviceContent, AdviceOut, StatsOut, WeakPointAdvice
from app.services import llm as llm_mod
from app.services.analytics import compute_stats

_MAX_SUMMARY = 600
_MAX_ADVICE = 400
_MAX_STEP = 200
_MAX_WEAK = 5
_MAX_STEPS = 4


def _clean_name(name: str) -> str:
    return " ".join(name.replace('"', "'").split())[:100]


def build_advice_content(stats: StatsOut) -> str:
    o = stats.overview
    pct = lambda x: f"{round(x * 100)}%"  # noqa: E731
    lines = [f"전체: 푼 문제 {o.total_answers}개, 정답 {o.correct_answers}개, 정답률 {pct(o.accuracy or 0)}"]
    lines.append(f"퀴즈 전체 풀이 {o.quiz_attempts}회, 아직 해결하지 못한 오답 {o.open_wrong}개")
    if stats.trend:
        lines.append("최근 퀴즈 점수 추이(오래된 것 → 최근): " + ", ".join(pct(t.accuracy) for t in stats.trend))
    lines.append(
        f"취약 개념 기준: {settings.weak_min_attempts}문제 이상 풀었고 정답률 {pct(settings.weak_accuracy)} 미만"
    )
    concepts = "\n".join(
        f'<concept name="{llm_mod._esc(_clean_name(c.concept))}" attempts="{c.attempts}" correct="{c.correct}" '
        f'accuracy="{pct(c.accuracy)}" weak="{str(c.weak).lower()}"/>'
        for c in stats.concepts
    )
    return "<stats>\n" + "\n".join(lines) + "\n<concepts>\n" + concepts + "\n</concepts>\n</stats>"


def clean_advice(raw: llm_mod.LLMAdvice, stats: StatsOut) -> AdviceContent:
    """모델 출력 검증: 취약 개념 목록에 없는 개념은 버리고 길이를 제한한다."""
    weak = {c.concept for c in stats.concepts if c.weak}
    summary = " ".join(raw.summary.split())[:_MAX_SUMMARY]
    if not summary:
        raise llm_mod.LLMError("AI 응답을 해석하지 못했습니다. 다시 시도해 주세요.")
    points, seen = [], set()
    for w in raw.weak_points:
        concept = w.concept.strip()
        text = " ".join(w.advice.split())[:_MAX_ADVICE]
        if concept in weak and concept not in seen and text:
            seen.add(concept)
            points.append(WeakPointAdvice(concept=concept, advice=text))
    steps = [" ".join(s.split())[:_MAX_STEP] for s in raw.next_steps]
    steps = [s for s in steps if s][:_MAX_STEPS]
    return AdviceContent(summary=summary, weak_points=points[:_MAX_WEAK], next_steps=steps)


def _out(row: StudyAdvice, answers_now: int) -> AdviceOut:
    return AdviceOut(
        advice=AdviceContent.model_validate(row.content),
        generated_at=row.generated_at,
        answers_at_generation=row.answers_at_generation,
        stale=answers_now > row.answers_at_generation,
    )


def get_advice(db: Session, user_id: uuid.UUID) -> AdviceOut | None:
    row = db.scalar(select(StudyAdvice).where(StudyAdvice.user_id == user_id))
    if row is None:
        return None
    return _out(row, compute_stats(db, user_id).overview.total_answers)


def generate_advice(db: Session, user_id: uuid.UUID) -> AdviceOut:
    stats = compute_stats(db, user_id)
    answers = stats.overview.total_answers
    if answers < settings.advice_min_answers:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"AI 조언은 문제를 {settings.advice_min_answers}개 이상 푼 뒤에 받을 수 있어요. (지금 {answers}개)",
        )
    row = db.scalar(select(StudyAdvice).where(StudyAdvice.user_id == user_id))
    if row is not None and row.answers_at_generation == answers:
        return _out(row, answers)  # 새로 푼 문제가 없으면 AI를 다시 부르지 않는다
    check_ai_rate_limit(user_id)
    try:
        content = clean_advice(llm_mod.get_llm().advise(build_advice_content(stats)), stats)
    except llm_mod.LLMError as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(e)) from e  # 실패해도 기존 조언은 그대로
    if row is None:
        row = StudyAdvice(user_id=user_id, content=content.model_dump(), answers_at_generation=answers)
        db.add(row)
    else:
        row.content = content.model_dump()
        row.answers_at_generation = answers
        row.generated_at = func.now()
    db.commit()
    db.refresh(row)
    return _out(row, answers)

