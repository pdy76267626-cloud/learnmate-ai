"use client";

import Link from "next/link";
import { Bar, pct } from "@/components/analytics/AnalyticsView";
import { AppShell } from "@/components/common/AppShell";
import { useAnalytics } from "@/hooks/useAnalytics";

export function DashboardShell() {
  const { stats } = useAnalytics(false);
  const o = stats?.overview;
  const weak = (stats?.concepts ?? []).filter((c) => c.weak).slice(0, 3);
  return (
    <AppShell>
      <h1 className="text-2xl font-semibold tracking-tight">대시보드</h1>
      <div className="mt-6 grid gap-4 sm:grid-cols-2">
        <Link
          href="/documents"
          className="rounded-xl border border-zinc-200 bg-white p-6 transition hover:border-indigo-300 hover:shadow-sm dark:border-zinc-800 dark:bg-zinc-950"
        >
          <h2 className="font-medium">내 자료</h2>
          <p className="mt-1 text-sm text-zinc-500">
            학습 자료(PDF, TXT)를 올리고 처리 상태를 확인합니다.
          </p>
        </Link>
        <Link
          href="/study"
          className="rounded-xl border border-zinc-200 bg-white p-6 transition hover:border-indigo-300 hover:shadow-sm dark:border-zinc-800 dark:bg-zinc-950"
        >
          <h2 className="font-medium">AI 질문</h2>
          <p className="mt-1 text-sm text-zinc-500">
            올린 자료에 대해 질문하면 근거와 출처(문서·페이지)와 함께 답합니다.
          </p>
        </Link>
        <Link
          href="/wrong-notes"
          className="rounded-xl border border-zinc-200 bg-white p-6 transition hover:border-indigo-300 hover:shadow-sm dark:border-zinc-800 dark:bg-zinc-950 sm:col-span-2"
        >
          <h2 className="font-medium">오답 노트</h2>
          <p className="mt-1 text-sm text-zinc-500">
            퀴즈에서 틀린 문제를 모아 다시 풀고, 맞히면 해결됨으로 옮깁니다.
          </p>
        </Link>
        <Link
          href="/analytics"
          className="rounded-xl border border-zinc-200 bg-white p-6 transition hover:border-indigo-300 hover:shadow-sm dark:border-zinc-800 dark:bg-zinc-950 sm:col-span-2"
        >
          <h2 className="font-medium">학습 분석</h2>
          {o && o.total_answers > 0 ? (
            <>
              <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
                푼 문제 <b>{o.total_answers}개</b> · 정답률{" "}
                <b>{pct(o.accuracy)}</b> · 다시 풀 오답 <b>{o.open_wrong}개</b>
              </p>
              {weak.length > 0 ? (
                <>
                  <p className="mt-3 text-xs text-zinc-500">취약 개념</p>
                  <ul className="mt-1 space-y-2" aria-label="취약 개념">
                    {weak.map((c) => (
                      <li key={c.concept} className="text-sm">
                        <div className="flex justify-between gap-3">
                          <span className="break-all">
                            <span aria-hidden>⚠ </span>
                            {c.concept}
                          </span>
                          <span className="shrink-0 text-zinc-600 dark:text-zinc-400">
                            {pct(c.accuracy)}
                          </span>
                        </div>
                        <div className="mt-1">
                          <Bar
                            value={c.accuracy}
                            label={`${c.concept}: ${c.attempts}문제 중 ${c.correct}문제 정답`}
                          />
                        </div>
                      </li>
                    ))}
                  </ul>
                </>
              ) : (
                <p className="mt-2 text-sm text-zinc-500">
                  지금은 취약한 개념이 없어요.
                </p>
              )}
            </>
          ) : (
            <p className="mt-1 text-sm text-zinc-500">
              {stats
                ? "퀴즈를 풀면 정답률과 취약 개념, AI 학습 조언이 여기에 나타납니다."
                : "불러오는 중…"}
            </p>
          )}
        </Link>
      </div>
    </AppShell>
  );
}
