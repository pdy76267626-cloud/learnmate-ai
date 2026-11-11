import uuid

import pytest
from sqlalchemy import func, select

from app.core.config import settings
from app.database.session import SessionLocal
from app.models import QuizAttempt, QuizAttemptSet
from tests.test_attempts import answers, make_quiz, questions_of, submit  # noqa: F401
from tests.test_quizzes import fake, gen, me, other, tmp_uploads, upload  # noqa: F401

URL = "/api/v1/wrong-notes"


def notes(c, **params):
    r = c.get(URL, params=params)
    assert r.status_code == 200, r.text
    return r.json()


def retry(c, ans):
    return c.post(f"{URL}/retry", json={"answers": ans})


def test_empty_when_nothing_attempted(me, fake):
    make_quiz(me)
    res = notes(me)
    assert res["items"] == [] and res["total"] == 0 and res["counts"] == {"open": 0, "resolved": 0}


def test_only_wrong_questions_appear(me, fake):
    d, qid = make_quiz(me)
    submit(me, qid, answers(qid, wrong={1, 3}))
    res = notes(me)
    assert res["counts"] == {"open": 2, "resolved": 0} and res["total"] == 2
    qs = {q: c for q, c in questions_of(qid)}
    for it in res["items"]:
        assert it["wrong_count"] == 1 and it["attempt_count"] == 1 and not it["resolved"]
        assert it["last_selected"] != it["correct_answer"] == qs[it["question_id"]]
        assert it["explanation"] and it["source"]["document_title"] == "a.txt"
        assert it["quiz_id"] == qid and it["quiz_title"] == "a.txt 퀴즈" and it["document_id"] == d
    assert res["concepts"] == sorted({i["concept"] for i in res["items"]})


def test_all_correct_leaves_no_notes(me, fake):
    d, qid = make_quiz(me)
    submit(me, qid, answers(qid))
    assert notes(me)["counts"] == {"open": 0, "resolved": 0}


def test_solving_quiz_again_correctly_resolves(me, fake):
    d, qid = make_quiz(me)
    submit(me, qid, answers(qid, wrong={0, 1}))
    assert notes(me)["counts"] == {"open": 2, "resolved": 0}
    submit(me, qid, answers(qid))  # 두 번째 풀이에서 모두 맞힘
    res = notes(me, state="all")
    assert res["counts"] == {"open": 0, "resolved": 2}
    assert all(i["resolved"] and i["wrong_count"] == 1 and i["attempt_count"] == 2 for i in res["items"])
    assert notes(me)["items"] == []  # 기본(open)에는 안 보인다
    assert len(notes(me, state="resolved")["items"]) == 2


def test_wrong_again_after_resolved_reopens_and_counts(me, fake):
    d, qid = make_quiz(me)
    submit(me, qid, answers(qid, wrong={0}))
    submit(me, qid, answers(qid))
    submit(me, qid, answers(qid, wrong={0}))
    (it,) = notes(me)["items"]
    assert not it["resolved"] and it["wrong_count"] == 2 and it["attempt_count"] == 3


def test_sorted_by_wrong_count_and_filters(me, fake):
    d, qid = make_quiz(me)
    submit(me, qid, answers(qid, wrong={0}))
    submit(me, qid, answers(qid))
    submit(me, qid, answers(qid, wrong={0, 1}))
    items = notes(me)["items"]
    assert [i["wrong_count"] for i in items] == [2, 1]  # 많이 틀린 것이 먼저(둘 다 미해결)
    first_concept = items[0]["concept"]
    only = notes(me, concept=first_concept)
    expected = sum(1 for i in items if i["concept"] == first_concept)
    assert only["total"] == expected >= 1 and all(i["concept"] == first_concept for i in only["items"])
    assert notes(me, concept="없는 개념")["total"] == 0
    assert only["counts"] == {"open": 2, "resolved": 0}  # counts 는 필터와 무관
    assert notes(me, document_id=d)["total"] == 2
    assert notes(me, document_id=str(uuid.uuid4()))["total"] == 0
    assert notes(me, limit=1)["total"] == 2 and len(notes(me, limit=1)["items"]) == 1
    assert len(notes(me, limit=1, offset=1)["items"]) == 1


def test_invalid_query_params(me):
    assert me.get(URL, params={"state": "weird"}).status_code == 422
    assert me.get(URL, params={"limit": 0}).status_code == 422
    assert me.get(URL, params={"limit": 201}).status_code == 422
    assert me.get(URL, params={"offset": -1}).status_code == 422


def test_isolated_between_users(me, other, fake):
    d, qid = make_quiz(me)
    submit(me, qid, answers(qid, wrong={0}))
    assert notes(other)["counts"] == {"open": 0, "resolved": 0}
    wrong_q = notes(me)["items"][0]
    # 남의 오답 문제를 내 이름으로 다시 풀어 정답을 알아내려는 시도
    r = retry(other, [{"question_id": wrong_q["question_id"], "selected": 0}])
    assert r.status_code == 422 and "correct_answer" not in r.text


def test_retry_marks_resolved_and_grades_on_server(me, fake):
    d, qid = make_quiz(me)
    submit(me, qid, answers(qid, wrong={0, 1, 2}))
    items = notes(me)["items"]
    assert len(items) == 3
    ans = [
        {"question_id": it["question_id"], "selected": it["correct_answer"] if k < 2 else (it["correct_answer"] + 1) % 4}
        for k, it in enumerate(items)
    ]
    r = retry(me, ans)
    assert r.status_code == 200
    res = r.json()
    assert (res["score"], res["total"]) == (2, 3)
    assert [i["is_correct"] for i in res["items"]] == [True, True, False]
    assert all(i["explanation"] for i in res["items"])
    after = notes(me, state="all")
    assert after["counts"] == {"open": 1, "resolved": 2}
    wrong_one = next(i for i in after["items"] if not i["resolved"])
    assert wrong_one["wrong_count"] == 2 and wrong_one["attempt_count"] == 2


def test_retry_does_not_pollute_quiz_history_or_cap(me, fake, monkeypatch):
    monkeypatch.setattr(settings, "max_attempts_per_quiz", 1)
    d, qid = make_quiz(me)
    submit(me, qid, answers(qid, wrong={0}))
    it = notes(me)["items"][0]
    assert retry(me, [{"question_id": it["question_id"], "selected": it["correct_answer"]}]).status_code == 200
    hist = me.get(f"/api/v1/quizzes/{qid}/attempts").json()
    assert len(hist) == 1 and (hist[0]["score"], hist[0]["total"]) == (4, 5)  # 재풀이는 풀이 기록에 안 섞인다
    with SessionLocal() as db:
        kinds = sorted(db.scalars(select(QuizAttemptSet.kind)).all())
    assert kinds == ["full", "retry"]
    # 전체 풀이 상한은 full 기록만 센다 (이미 1개 → 409)
    assert submit(me, qid, answers(qid)).status_code == 409


def test_retry_rejects_invalid_requests_without_trace(me, fake):
    d, qid = make_quiz(me)
    submit(me, qid, answers(qid, wrong={0}))
    it = notes(me)["items"][0]
    right = [q for q, _ in questions_of(qid) if q != it["question_id"]][0]  # 맞힌 문제(오답 노트에 없음)
    ok = {"question_id": it["question_id"], "selected": 0}
    cases = {
        "빈 목록": [],
        "중복": [ok, ok],
        "맞힌 문제": [{"question_id": right, "selected": 0}],
        "없는 문제": [{"question_id": str(uuid.uuid4()), "selected": 0}],
        "범위 초과": [{**ok, "selected": 4}],
        "추가 필드": [{**ok, "is_correct": True}],
    }
    with SessionLocal() as db:
        before = db.scalar(select(func.count()).select_from(QuizAttempt))
    for name, ans in cases.items():
        assert retry(me, ans).status_code == 422, name
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(QuizAttempt)) == before


def test_retry_spans_multiple_quizzes(me, fake):
    d1, q1 = make_quiz(me)
    d2, q2 = make_quiz(me)
    submit(me, q1, answers(q1, wrong={0}))
    submit(me, q2, answers(q2, wrong={0}))
    items = notes(me)["items"]
    assert {i["quiz_id"] for i in items} == {q1, q2}
    r = retry(me, [{"question_id": i["question_id"], "selected": i["correct_answer"]} for i in items])
    assert r.json()["score"] == 2
    assert notes(me)["counts"] == {"open": 0, "resolved": 2}
    with SessionLocal() as db:
        assert db.scalars(select(QuizAttemptSet.kind)).all().count("retry") == 2


def test_notes_removed_with_quiz_and_survive_document_deletion(me, fake):
    d, qid = make_quiz(me)
    submit(me, qid, answers(qid, wrong={0}))
    assert me.delete(f"/api/v1/documents/{d}").status_code == 204
    (it,) = notes(me)["items"]
    assert it["source"] is None  # 자료가 지워져도 노트는 남고 출처만 비어 있다
    assert me.delete(f"/api/v1/quizzes/{qid}").status_code == 204
    assert notes(me)["counts"] == {"open": 0, "resolved": 0}


def test_login_required(client):
    assert client.get(URL).status_code == 401
    assert client.post(f"{URL}/retry", json={"answers": []}).status_code == 401
