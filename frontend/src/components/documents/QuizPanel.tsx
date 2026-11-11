"use client";

import Link from "next/link";
import { useState } from "react";
import type { useQuizzes } from "@/hooks/useQuizzes";
import { ApiError } from "@/lib/api";
import { DIFFICULTY_LABEL, type Difficulty, type DocumentDetail, type QuizItem } from "@/types";

const COUNTS = [3, 5, 8, 10];

function msg(err: unknown) {
  return err instanceof ApiError ? err.message : "서버에 연결할 수 없습니다.";
}

function QuizRow({ quiz, onDelete }: { quiz: QuizItem; onDelete: (id: string) => Promise<void> }) {
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const when = new Date(quiz.created_at).toLocaleString("ko-KR", { dateStyle: "medium", timeStyle: "short" });
  return (
    <li className="p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="min-w-0">
          {quiz.status === "completed" ? (
            <Link href={`/quizzes/${quiz.id}`} className="font-medium hover:text-indigo-600 hover:underline">
              {quiz.title}
            </Link>
          ) : (
            <span className="font-medium">{quiz.title}</span>
          )}
          <p className="mt-0.5 text-xs text-zinc-500">
            {DIFFICULTY_LABEL[quiz.difficulty]} · {when}
            {quiz.status === "completed" && ` · ${quiz.question_count}문항`}
          </p>
        </div>
        <div className="flex items-center gap-2 text-sm">
          {quiz.status === "generating" && (
            <span role="status" className="flex items-center gap-2 text-amber-700 dark:text-amber-300">
              <span className="h-2 w-2 animate-pulse rounded-full bg-amber-500" aria-hidden />
              문제 만드는 중…
            </span>
          )}
          {quiz.status === "completed" && (
            <Link
              href={`/quizzes/${quiz.id}`}
              className="rounded-lg border border-zinc-300 px-3 py-1 hover:bg-zinc-100 dark:border-zinc-700 dark:hover:bg-zinc-900"
            >
              문제 보기
            </Link>
          )}
          {quiz.status !== "generating" &&
            (confirming ? (
              <>
                <button
                  onClick={async () => {
                    try {
                      await onDelete(quiz.id);
                    } catch (err) {
                      setError(msg(err));
                      setConfirming(false);
                    }
                  }}
                  className="rounded-lg bg-red-600 px-3 py-1 font-medium text-white hover:bg-red-700"
                >
                  삭제 확인
                </button>
                <button
                  onClick={() => setConfirming(false)}
                  className="rounded-lg border border-zinc-300 px-3 py-1 dark:border-zinc-700"
                >
                  취소
                </button>
              </>
            ) : (
              <button
                onClick={() => setConfirming(true)}
                aria-label={`${quiz.title} 삭제`}
                className="rounded-lg border border-zinc-300 px-3 py-1 hover:bg-zinc-100 dark:border-zinc-700 dark:hover:bg-zinc-900"
              >
                삭제
              </button>
            ))}
        </div>
      </div>
      {quiz.status === "failed" && quiz.error && (
        <p role="alert" className="mt-2 text-sm text-red-600 dark:text-red-400">
          {quiz.error}
        </p>
      )}
      {error && (
        <p role="alert" className="mt-2 text-sm text-red-600 dark:text-red-400">
          {error}
        </p>
      )}
    </li>
  );
}

export function QuizPanel({ doc, data }: { doc: DocumentDetail; data: ReturnType<typeof useQuizzes> }) {
  const { quizzes, error, generate, remove } = data;
  const [count, setCount] = useState(5);
  const [difficulty, setDifficulty] = useState<Difficulty>("medium");
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const hasConcepts = doc.concepts.length > 0;
  const generating = quizzes?.some((q) => q.status === "generating") ?? false;
  const canMake = doc.status === "completed" && hasConcepts && !generating && !busy;

  async function make() {
    setBusy(true);
    setFormError(null);
    try {
      await generate(count, difficulty);
    } catch (err) {
      setFormError(msg(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-labelledby="quiz-h" className="space-y-3">
      <h2 id="quiz-h" className="text-lg font-semibold">
        연습 문제
      </h2>

      <div className="flex flex-wrap items-end gap-3 rounded-xl border border-zinc-200 bg-white p-4 text-sm dark:border-zinc-800 dark:bg-zinc-950">
        <label className="flex flex-col gap-1">
          <span className="text-zinc-600 dark:text-zinc-400">문항 수</span>
          <select
            value={count}
            onChange={(e) => setCount(Number(e.target.value))}
            className="rounded-lg border border-zinc-300 bg-white px-3 py-2 dark:border-zinc-700 dark:bg-zinc-900"
          >
            {COUNTS.map((c) => (
              <option key={c} value={c}>
                {c}문항
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-zinc-600 dark:text-zinc-400">난이도</span>
          <select
            value={difficulty}
            onChange={(e) => setDifficulty(e.target.value as Difficulty)}
            className="rounded-lg border border-zinc-300 bg-white px-3 py-2 dark:border-zinc-700 dark:bg-zinc-900"
          >
            {(Object.keys(DIFFICULTY_LABEL) as Difficulty[]).map((d) => (
              <option key={d} value={d}>
                {DIFFICULTY_LABEL[d]}
              </option>
            ))}
          </select>
        </label>
        <button
          onClick={make}
          disabled={!canMake}
          className="rounded-lg bg-indigo-600 px-4 py-2 font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          {generating || busy ? "문제 만드는 중…" : "문제 만들기"}
        </button>
      </div>

      {!hasConcepts && (
        <p className="text-sm text-zinc-500">
          문제는 핵심 개념을 바탕으로 만듭니다. 위에서 먼저 <b>AI 요약</b>을 만들어 주세요.
        </p>
      )}
      {formError && (
        <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 dark:bg-red-950 dark:text-red-300">
          {formError}
        </p>
      )}
      {error && (
        <p role="alert" className="text-sm text-red-600 dark:text-red-400">
          {error}
        </p>
      )}

      {quizzes === null ? (
        <div className="h-14 animate-pulse rounded-xl bg-zinc-100 dark:bg-zinc-900" aria-busy />
      ) : quizzes.length === 0 ? (
        <p className="rounded-xl border border-dashed border-zinc-300 p-6 text-center text-sm text-zinc-500 dark:border-zinc-700">
          아직 만든 문제가 없습니다.
        </p>
      ) : (
        <ul className="divide-y divide-zinc-200 overflow-hidden rounded-xl border border-zinc-200 bg-white dark:divide-zinc-800 dark:border-zinc-800 dark:bg-zinc-950">
          {quizzes.map((q) => (
            <QuizRow key={q.id} quiz={q} onDelete={remove} />
          ))}
        </ul>
      )}
    </section>
  );
}
