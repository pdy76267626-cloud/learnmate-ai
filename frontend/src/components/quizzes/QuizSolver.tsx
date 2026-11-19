"use client";

import Link from "next/link";
import { useState } from "react";
import { useAttempts } from "@/hooks/useAttempts";
import { ApiError } from "@/lib/api";
import { identityOrder, randomOrders, remapResultItem, type Order } from "@/lib/shuffle";
import type { AttemptResult, QuizDetail } from "@/types";

const LABELS = ["①", "②", "③", "④"];

function msg(err: unknown) {
  return err instanceof ApiError ? err.message : "서버에 연결할 수 없습니다.";
}

function ResultView({
  result,
  quiz,
  onRetry,
}: {
  result: AttemptResult;
  quiz: QuizDetail;
  onRetry: () => void;
}) {
  const pct = result.total ? Math.round((result.score / result.total) * 100) : 0;
  return (
    <div>
      <div
        role="status"
        className="rounded-xl border border-indigo-200 bg-indigo-50 p-5 dark:border-indigo-900 dark:bg-indigo-950"
      >
        <p className="text-sm text-indigo-700 dark:text-indigo-300">채점 결과</p>
        <p className="mt-1 text-3xl font-semibold text-indigo-900 dark:text-indigo-100">
          {result.score} / {result.total}
          <span className="ml-2 text-lg font-normal">({pct}%)</span>
        </p>
        <div className="mt-4 flex flex-wrap gap-2 text-sm">
          <button
            onClick={onRetry}
            className="rounded-lg bg-indigo-600 px-4 py-2 font-medium text-white hover:bg-indigo-700"
          >
            다시 풀기
          </button>
          <Link
            href={quiz.document_id ? `/documents/${quiz.document_id}` : "/documents"}
            className="rounded-lg border border-zinc-300 bg-white px-4 py-2 hover:bg-zinc-100 dark:border-zinc-700 dark:bg-zinc-900"
          >
            자료로 돌아가기
          </Link>
        </div>
      </div>

      <ol className="mt-6 space-y-6">
        {result.items.map((it, i) => (
          <li
            key={it.question_id}
            className={`rounded-xl border bg-white p-5 dark:bg-zinc-950 ${
              it.is_correct
                ? "border-emerald-300 dark:border-emerald-800"
                : "border-red-300 dark:border-red-900"
            }`}
          >
            <div className="flex items-start justify-between gap-3">
              <p className="break-words font-medium">
                <span className="mr-2">{it.is_correct ? "⭕" : "❌"}</span>
                {i + 1}. {it.question_text}
              </p>
              <span className="shrink-0 rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                {it.concept}
              </span>
            </div>
            <ul className="mt-3 space-y-2 text-sm">
              {it.options.map((o, j) => {
                const isCorrect = j === it.correct_answer;
                const isMine = j === it.selected;
                const cls = isCorrect
                  ? "border-emerald-400 bg-emerald-50 dark:border-emerald-700 dark:bg-emerald-950"
                  : isMine
                    ? "border-red-400 bg-red-50 dark:border-red-800 dark:bg-red-950"
                    : "border-zinc-200 dark:border-zinc-800";
                return (
                  <li key={j} className={`flex items-start justify-between gap-3 rounded-lg border px-3 py-2 ${cls}`}>
                    <span>
                      <span className="mr-2 text-zinc-500">{LABELS[j]}</span>
                      {o}
                    </span>
                    <span className="shrink-0 text-xs font-medium">
                      {isCorrect && <span className="text-emerald-700 dark:text-emerald-300">정답</span>}
                      {isCorrect && isMine && " · "}
                      {isMine && (
                        <span className={isCorrect ? "text-emerald-700 dark:text-emerald-300" : "text-red-700 dark:text-red-300"}>
                          내 선택
                        </span>
                      )}
                    </span>
                  </li>
                );
              })}
            </ul>
            {it.explanation && (
              <p className="mt-3 rounded-lg bg-zinc-50 px-3 py-2 text-sm text-zinc-700 dark:bg-zinc-900 dark:text-zinc-300">
                <b>해설</b> {it.explanation}
              </p>
            )}
            {it.source && (it.source.document_title || it.source.page) && (
              <p className="mt-2 text-xs text-zinc-500">
                출처: {it.source.document_title ?? "자료"}
                {it.source.page ? ` · ${it.source.page}쪽` : ""}
              </p>
            )}
          </li>
        ))}
      </ol>
    </div>
  );
}

export function QuizSolver({ quiz }: { quiz: QuizDetail }) {
  const { attempts, submit, open } = useAttempts(quiz.id);
  const [picked, setPicked] = useState<Record<string, number>>({});
  // 처음 풀 때는 저장된 보기 순서 그대로, 다시 풀 때마다 보기 순서를 새로 섞는다 (위치로 외우는 것 방지)
  const [orders, setOrders] = useState<Record<string, Order> | null>(null);
  const [result, setResult] = useState<AttemptResult | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const answered = quiz.questions.filter((q) => picked[q.id] !== undefined).length;
  const allAnswered = answered === quiz.questions.length;

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!allAnswered || submitting) return;
    setSubmitting(true);
    setError(null);
    try {
      const orderOf = (id: string, n: number) => orders?.[id] ?? identityOrder(n);
      const res = await submit(
        quiz.questions.map((q) => ({ question_id: q.id, selected: orderOf(q.id, q.options.length)[picked[q.id]] })),
      );
      // 결과 화면도 방금 풀 때 본 보기 순서로 보여준다
      setResult({ ...res, items: res.items.map((it) => remapResultItem(it, orders?.[it.question_id])) });
      window.scrollTo({ top: 0 });
    } catch (err) {
      setError(msg(err));
    } finally {
      setSubmitting(false);
    }
  }

  async function openPast(id: string) {
    setError(null);
    try {
      setResult(await open(id));
      window.scrollTo({ top: 0 });
    } catch (err) {
      setError(msg(err));
    }
  }

  const history = attempts && attempts.length > 0 && (
    <section aria-labelledby="hist-h" className="mt-10">
      <h2 id="hist-h" className="mb-3 text-lg font-semibold">
        이전 풀이 기록
      </h2>
      <ul className="divide-y divide-zinc-200 overflow-hidden rounded-xl border border-zinc-200 bg-white dark:divide-zinc-800 dark:border-zinc-800 dark:bg-zinc-950">
        {attempts.map((a) => (
          <li key={a.id} className="flex items-center justify-between gap-3 px-4 py-3 text-sm">
            <span>
              <b>
                {a.score} / {a.total}
              </b>
              <span className="ml-3 text-zinc-500">
                {new Date(a.submitted_at).toLocaleString("ko-KR", { dateStyle: "medium", timeStyle: "short" })}
              </span>
            </span>
            <button
              onClick={() => openPast(a.id)}
              aria-label={`${a.score}/${a.total} 풀이 결과 보기`}
              className="rounded-lg border border-zinc-300 px-3 py-1 hover:bg-zinc-100 dark:border-zinc-700 dark:hover:bg-zinc-900"
            >
              결과 보기
            </button>
          </li>
        ))}
      </ul>
    </section>
  );

  if (result) {
    return (
      <>
        {error && (
          <p role="alert" className="mb-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 dark:bg-red-950 dark:text-red-300">
            {error}
          </p>
        )}
        <ResultView
          result={result}
          quiz={quiz}
          onRetry={() => {
            setResult(null);
            setPicked({});
            setOrders(randomOrders(quiz.questions.map((q) => ({ id: q.id, n: q.options.length }))));
            setError(null);
            window.scrollTo({ top: 0 });
          }}
        />
        {history}
      </>
    );
  }

  return (
    <>
      <form onSubmit={onSubmit}>
        <ol className="space-y-6">
          {quiz.questions.map((q, i) => (
            <li
              key={q.id}
              className="rounded-xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950"
            >
              <fieldset>
                <legend className="w-full">
                  <span className="flex items-start justify-between gap-3">
                    <span className="break-words font-medium">
                      <span className="mr-2 text-indigo-600 dark:text-indigo-400">{i + 1}.</span>
                      {q.question_text}
                    </span>
                    <span className="shrink-0 rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                      {q.concept}
                    </span>
                  </span>
                </legend>
                <div className="mt-3 space-y-2 text-sm">
                  {(orders?.[q.id] ?? identityOrder(q.options.length)).map((k, j) => (
                    <label
                      key={j}
                      className={`flex cursor-pointer items-start gap-3 rounded-lg border px-3 py-2 hover:bg-zinc-50 dark:hover:bg-zinc-900 ${
                        picked[q.id] === j
                          ? "border-indigo-500 bg-indigo-50 dark:border-indigo-500 dark:bg-indigo-950"
                          : "border-zinc-200 dark:border-zinc-800"
                      }`}
                    >
                      <input
                        type="radio"
                        name={`q-${q.id}`}
                        checked={picked[q.id] === j}
                        onChange={() => setPicked((p) => ({ ...p, [q.id]: j }))}
                        className="mt-1"
                      />
                      <span>
                        <span className="mr-2 text-zinc-500">{LABELS[j]}</span>
                        {q.options[k]}
                      </span>
                    </label>
                  ))}
                </div>
              </fieldset>
            </li>
          ))}
        </ol>

        {error && (
          <p role="alert" className="mt-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 dark:bg-red-950 dark:text-red-300">
            {error}
          </p>
        )}
        <div className="sticky bottom-0 mt-6 flex items-center justify-between gap-3 border-t border-zinc-200 bg-white/90 py-3 backdrop-blur dark:border-zinc-800 dark:bg-zinc-950/90">
          <p className="text-sm text-zinc-600 dark:text-zinc-400" aria-live="polite">
            {allAnswered ? "모든 문제에 답했어요." : `${answered} / ${quiz.questions.length} 문제에 답했어요`}
          </p>
          <button
            type="submit"
            disabled={!allAnswered || submitting}
            className="rounded-lg bg-indigo-600 px-5 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {submitting ? "채점 중…" : "제출하고 채점하기"}
          </button>
        </div>
      </form>
      {history}
    </>
  );
}
