import uuid

import pytest
from sqlalchemy import func, select

from app.core.config import settings
from app.database.session import SessionLocal
from app.models import Question, Quiz, QuizAttempt, QuizAttemptSet
from tests.test_quizzes import fake, gen, me, other, tmp_uploads, upload  # noqa: F401  (fixtures 재사용)


def make_quiz(c, **kw):
    d = upload(c)
    qid = gen(c, d, count=5).json()["id"]
    return d, qid


def questions_of(qid):
    with SessionLocal() as db:
        qs = db.scalars(select(Question).where(Question.quiz_id == uuid.UUID(qid)).order_by(Question.position)).all()
        return [(str(q.id), q.correct_answer) for q in qs]


def answers(qid, wrong=()):
    """wrong 에 든 위치(0부터)의 문제는 일부러 틀린 보기를 고른다."""
    out = []
    for i, (q, correct) in enumerate(questions_of(qid)):
        out.append({"question_id": q, "selected": (correct + 1) % 4 if i in wrong else correct})
    return out


def submit(c, qid, ans):
    return c.post(f"/api/v1/quizzes/{qid}/attempts", json={"answers": ans})


def sets_count():
    with SessionLocal() as db:
        return db.scalar(select(func.count()).select_from(QuizAttemptSet)), db.scalar(
            select(func.count()).select_from(QuizAttempt)
        )


def test_all_correct(me, fake):
    d, qid = make_quiz(me)
    r = submit(me, qid, answers(qid))
    assert r.status_code == 201
    res = r.json()
    assert res["score"] == res["total"] == 5 and len(res["items"]) == 5
    for it in res["items"]:
        assert it["is_correct"] and it["selected"] == it["correct_answer"]
        assert it["options"][it["correct_answer"]].startswith("정답 보기")  # 섞인 뒤에도 정답 위치가 맞다
        assert it["explanation"] and it["source"]["document_title"] == "a.txt"
    assert [i["position"] for i in res["items"]] == [0, 1, 2, 3, 4]


def test_mixed_score_is_computed_by_server(me, fake):
    d, qid = make_quiz(me)
    res = submit(me, qid, answers(qid, wrong={1, 3})).json()
    assert res["score"] == 3 and res["total"] == 5
    assert [i["is_correct"] for i in res["items"]] == [True, False, True, False, True]
    assert sets_count() == (1, 5)


def test_all_wrong(me, fake):
    d, qid = make_quiz(me)
    assert submit(me, qid, answers(qid, wrong={0, 1, 2, 3, 4})).json()["score"] == 0


def test_client_cannot_inject_grading_fields(me, fake):
    d, qid = make_quiz(me)
    ans = answers(qid)
    ans[0]["is_correct"] = True
    assert submit(me, qid, ans).status_code == 422
    r = me.post(f"/api/v1/quizzes/{qid}/attempts", json={"answers": answers(qid), "score": 5})
    assert r.status_code == 422
    assert sets_count() == (0, 0)


def test_invalid_submissions_leave_no_trace(me, fake):
    d, qid = make_quiz(me)
    full = answers(qid)
    d2, qid2 = make_quiz(me)
    foreign = questions_of(qid2)[0][0]
    cases = {
        "일부만": full[:4],
        "중복": full + [full[0]],
        "다른 퀴즈의 문제": full[:4] + [{"question_id": foreign, "selected": 0}],
        "없는 문제": full[:4] + [{"question_id": str(uuid.uuid4()), "selected": 0}],
        "범위 초과": [{**full[0], "selected": 4}] + full[1:],
        "음수": [{**full[0], "selected": -1}] + full[1:],
        "빈 목록": [],
    }
    for name, ans in cases.items():
        assert submit(me, qid, ans).status_code == 422, name
    assert sets_count() == (0, 0)


def test_quiz_must_be_completed(me, fake):
    d, qid = make_quiz(me)
    with SessionLocal() as db:
        db.get(Quiz, uuid.UUID(qid)).status = "generating"
        db.commit()
    assert submit(me, qid, answers(qid)).status_code == 409
    assert sets_count() == (0, 0)


def test_other_users_are_blocked(me, other, fake):
    d, qid = make_quiz(me)
    mine = submit(me, qid, answers(qid)).json()
    assert submit(other, qid, answers(qid)).status_code == 404
    assert other.get(f"/api/v1/quizzes/{qid}/attempts").status_code == 404
    assert other.get(f"/api/v1/quizzes/attempts/{mine['id']}").status_code == 404
    assert sets_count() == (1, 5)
    assert me.get(f"/api/v1/quizzes/attempts/{mine['id']}").status_code == 200


def test_history_order_and_review(me, fake):
    d, qid = make_quiz(me)
    first = submit(me, qid, answers(qid, wrong={0})).json()
    second = submit(me, qid, answers(qid)).json()
    hist = me.get(f"/api/v1/quizzes/{qid}/attempts").json()
    assert [h["id"] for h in hist] == [second["id"], first["id"]]
    assert [(h["score"], h["total"]) for h in hist] == [(5, 5), (4, 5)]
    assert not ({"items", "correct_answer"} & set(hist[0]))  # 목록에는 문제별 정답이 없다
    review = me.get(f"/api/v1/quizzes/attempts/{first['id']}").json()
    assert review == first  # 제출 직후 결과와 나중에 다시 본 결과가 같다


def test_quiz_delete_cascades_attempts(me, fake):
    d, qid = make_quiz(me)
    submit(me, qid, answers(qid))
    assert me.delete(f"/api/v1/quizzes/{qid}").status_code == 204
    assert sets_count() == (0, 0)


def test_result_survives_document_deletion(me, fake):
    d, qid = make_quiz(me)
    assert me.delete(f"/api/v1/documents/{d}").status_code == 204
    res = submit(me, qid, answers(qid)).json()
    assert res["score"] == 5 and all(i["source"] is None for i in res["items"])


def test_attempt_cap(me, fake, monkeypatch):
    monkeypatch.setattr(settings, "max_attempts_per_quiz", 1)
    d, qid = make_quiz(me)
    assert submit(me, qid, answers(qid)).status_code == 201
    assert submit(me, qid, answers(qid)).status_code == 409


def test_login_required(client):
    q = uuid.uuid4()
    assert client.post(f"/api/v1/quizzes/{q}/attempts", json={"answers": []}).status_code == 401
    assert client.get(f"/api/v1/quizzes/{q}/attempts").status_code == 401
    assert client.get(f"/api/v1/quizzes/attempts/{q}").status_code == 401
