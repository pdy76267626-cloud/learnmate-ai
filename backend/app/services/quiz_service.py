"""AI 문제 생성: 자료 발췌 선택 → 모델 호출 → 결과 검증·정리 → 저장.

모델 출력은 믿지 않고 항목마다 검증한다 (보기 4개·서로 다름, 정답 위치 범위, 개념은 documents.concepts 중에서만,
근거 번호는 실제로 준 발췌 범위 안). 조건을 못 지키는 문제는 버린다.
"""

import logging
import math
import random
import re
import uuid
from dataclasses import dataclass

from sqlalchemy import select

from app.core.config import settings
from app.database.session import SessionLocal, limit_lock_wait
from app.models import Document, DocumentChunk, Question, Quiz
from app.services import llm as llm_mod
from app.services.llm import LLMError, LLMQuestion, build_quiz_content

log = logging.getLogger(__name__)

QUESTION_MIN, QUESTION_MAX = 5, 500
CHOICE_MAX = 200
EXPLANATION_MAX = 600
_MARKER = re.compile(r"^\s*(?:\(?[A-Da-d]\)|[A-Da-d][.)]|[①②③④⑤])\s+")


@dataclass
class Source:
    chunk_id: uuid.UUID
    text: str


@dataclass
class ValidQuestion:
    text: str
    options: list[str]
    answer: int
    explanation: str
    concept: str
    chunk_id: uuid.UUID


def select_sources(chunks: list[Source], max_chars: int) -> list[Source]:
    """자료가 길면 문서 전체에서 고르게 뽑아 글자 수 상한 안에 맞춘다 (앞부분만 쓰지 않도록)."""
    total = sum(len(c.text) for c in chunks)
    if total <= max_chars:
        return list(chunks)
    stride = math.ceil(total / max_chars)
    picked, used = [], 0
    for c in chunks[::stride]:
        if used + len(c.text) > max_chars:
            break
        picked.append(c)
        used += len(c.text)
    return picked or chunks[:1]


def _norm(t: str) -> str:
    return re.sub(r"\W+", "", t.casefold())


def check_question(q: LLMQuestion, canon: dict[str, str], n_sources: int) -> str | None:
    """문제 하나가 조건을 지키는지 본다. 문제가 없으면 None, 있으면 버리는 이유(한국어)를 돌려준다."""
    text = q.question.strip()
    if not (QUESTION_MIN <= len(text) <= QUESTION_MAX):
        return "문제 문장 길이가 범위 밖"
    choices = [_MARKER.sub("", c).strip() for c in q.choices]
    if len(choices) != 4:
        return f"보기가 {len(choices)}개 (4개여야 함)"
    if any(not c or len(c) > CHOICE_MAX for c in choices):
        return "빈 보기이거나 너무 긴 보기"
    if len({_norm(c) for c in choices}) != 4:  # 같은 보기가 있으면 정답이 모호
        return "서로 같은 보기가 있음"
    if not isinstance(q.answer_index, int) or isinstance(q.answer_index, bool) or not 0 <= q.answer_index <= 3:
        return "정답 위치가 0~3 밖"
    expl = q.explanation.strip()
    if not expl or len(expl) > EXPLANATION_MAX:
        return "해설이 비었거나 너무 김"
    if q.concept.casefold().strip() not in canon:  # 목록에 없는 개념은 통계가 깨지므로 버린다
        return f"핵심 개념 목록에 없는 개념({q.concept!r})"
    if not 1 <= q.source <= n_sources:
        return f"근거 번호({q.source})가 범위 밖"
    return None


def validate_questions(
    raw: list[LLMQuestion],
    concepts: list[str],
    sources: list[Source],
    count: int,
    rng: random.Random | None = None,
    drops: list[str] | None = None,
) -> list[ValidQuestion]:
    """drops 를 주면 버려진 문제의 이유가 거기에 쌓인다(평가 도구용)."""
    rng = rng or random.Random()
    canon = {c.casefold().strip(): c for c in concepts}
    out: list[ValidQuestion] = []
    seen: set[str] = set()
    for q in raw:
        reason = check_question(q, canon, len(sources))
        if reason is None and _norm(q.question.strip()) in seen:
            reason = "같은 문제가 중복됨"
        if reason:
            if drops is not None:
                drops.append(reason)
            continue
        choices = [_MARKER.sub("", c).strip() for c in q.choices]
        # 정답 위치 편향 방지: 보기를 서버에서 섞고 정답 위치를 다시 계산
        order = list(range(4))
        rng.shuffle(order)
        options = [choices[i] for i in order]
        answer = order.index(q.answer_index)
        seen.add(_norm(q.question.strip()))
        out.append(
            ValidQuestion(
                q.question.strip(), options, answer, q.explanation.strip(),
                canon[q.concept.casefold().strip()], sources[q.source - 1].chunk_id,
            )
        )
        if len(out) >= count:
            break
    return out


def required_count(count: int) -> int:
    """요청 개수의 절반(올림) 이상 쓸 수 있어야 성공으로 본다."""
    return max(1, math.ceil(count / 2))


def generate_quiz(quiz_id: uuid.UUID, count: int, difficulty: str) -> None:
    """BackgroundTasks 에서 실행. 결과는 quizzes.status/error 와 questions 에 저장한다."""
    with SessionLocal() as db:
        quiz = db.get(Quiz, quiz_id)
        if quiz is None:
            return
        try:
            doc = db.get(Document, quiz.document_id) if quiz.document_id else None
            if doc is None:
                raise LLMError("자료를 찾을 수 없습니다.")
            rows = db.execute(
                select(DocumentChunk.id, DocumentChunk.content)
                .where(DocumentChunk.document_id == doc.id, DocumentChunk.user_id == quiz.user_id)
                .order_by(DocumentChunk.chunk_index)
            ).all()
            sources = select_sources([Source(r.id, r.content) for r in rows], settings.quiz_source_chars)
            concepts = [str(c) for c in (doc.concepts or [])]
            if not sources or not concepts:
                raise LLMError("문제를 만들 자료나 핵심 개념이 없습니다.")
            content = build_quiz_content(count, difficulty, concepts, [s.text for s in sources])
            result = llm_mod.get_llm().generate_quiz(content)
            valid = validate_questions(result.questions, concepts, sources, count)
            need = required_count(count)
            if len(valid) < need:
                raise LLMError(
                    f"AI가 만든 문제 {len(result.questions)}개 중 조건에 맞는 문제가 {len(valid)}개뿐이라 "
                    "저장하지 않았습니다. 다시 시도해 주세요."
                )
            for i, v in enumerate(valid):
                db.add(
                    Question(
                        quiz_id=quiz.id,
                        position=i,
                        question_text=v.text,
                        options=v.options,
                        correct_answer=v.answer,
                        explanation=v.explanation,
                        concept=v.concept,
                        source_chunk_id=v.chunk_id,
                    )
                )
            quiz.question_count, quiz.status, quiz.error = len(valid), "completed", None
        except LLMError as e:
            db.rollback()
            quiz = db.get(Quiz, quiz_id)
            if quiz is None:
                return
            quiz.status, quiz.error = "failed", str(e)
        except Exception:
            log.exception("quiz generation failed: %s", quiz_id)
            db.rollback()
            quiz = db.get(Quiz, quiz_id)
            if quiz is None:
                return
            quiz.status, quiz.error = "failed", "문제를 만드는 중 오류가 발생했습니다. 다시 시도해 주세요."
        try:
            db.commit()
        except Exception:
            log.exception("could not save quiz: %s", quiz_id)
            db.rollback()


def fail_interrupted_quizzes() -> int:
    with SessionLocal() as db:
        limit_lock_wait(db)
        stuck = db.scalars(select(Quiz).where(Quiz.status == "generating")).all()
        for q in stuck:
            q.status, q.error = "failed", "서버가 재시작되어 문제 생성이 중단되었습니다. 다시 시도해 주세요."
        db.commit()
        return len(stuck)
