"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { AppShell } from "@/components/common/AppShell";
import { QuizSolver } from "@/components/quizzes/QuizSolver";
import { useQuizDetail } from "@/hooks/useQuizDetail";
import { DIFFICULTY_LABEL } from "@/types";

export function QuizDetailView() {
  const { id } = useParams<{ id: string }>();
  const { quiz, notFound, error } = useQuizDetail(id);
  const back = quiz?.document_id ? `/documents/${quiz.document_id}` : "/documents";

  return (
    <AppShell>
      <Link href={back} className="text-sm text-zinc-500 hover:underline">
        ← 자료로 돌아가기
      </Link>

      {notFound ? (
        <p className="mt-6 rounded-xl border border-dashed border-zinc-300 p-10 text-center text-sm text-zinc-500 dark:border-zinc-700">
          퀴즈를 찾을 수 없습니다. 삭제되었거나 접근할 수 없는 퀴즈입니다.
        </p>
      ) : (
        <>
          <h1 className="mt-2 break-words text-2xl font-semibold tracking-tight">
            {quiz ? quiz.title : <span className="inline-block h-8 w-64 animate-pulse rounded bg-zinc-100 dark:bg-zinc-900" />}
          </h1>
          {quiz && (
            <p className="mt-1 text-sm text-zinc-500">
              {DIFFICULTY_LABEL[quiz.difficulty]}
              {quiz.status === "completed" && ` · ${quiz.question_count}문항`}
            </p>
          )}
          {error && (
            <p role="alert" className="mt-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 dark:bg-red-950 dark:text-red-300">
              {error}
            </p>
          )}
          {quiz?.status === "generating" && (
            <p role="status" className="mt-6 flex items-center gap-2 text-sm text-amber-700 dark:text-amber-300">
              <span className="h-2 w-2 animate-pulse rounded-full bg-amber-500" aria-hidden />
              문제를 만드는 중입니다. 잠시만 기다려 주세요.
            </p>
          )}
          {quiz?.status === "failed" && (
            <p role="alert" className="mt-6 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 dark:bg-red-950 dark:text-red-300">
              {quiz.error ?? "문제를 만들지 못했습니다."}
            </p>
          )}

          {quiz?.status === "completed" && (
            <div className="mt-6">
              <QuizSolver quiz={quiz} />
            </div>
          )}
        </>
      )}
    </AppShell>
  );
}
