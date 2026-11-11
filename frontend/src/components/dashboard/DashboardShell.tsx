"use client";

import Link from "next/link";
import { AppShell } from "@/components/common/AppShell";

export function DashboardShell() {
  return (
    <AppShell>
      <h1 className="text-2xl font-semibold tracking-tight">대시보드</h1>
      <div className="mt-6 grid gap-4 sm:grid-cols-2">
        <Link
          href="/documents"
          className="rounded-xl border border-zinc-200 bg-white p-6 transition hover:border-indigo-300 hover:shadow-sm dark:border-zinc-800 dark:bg-zinc-950"
        >
          <h2 className="font-medium">내 자료</h2>
          <p className="mt-1 text-sm text-zinc-500">학습 자료(PDF, TXT)를 올리고 처리 상태를 확인합니다.</p>
        </Link>
        <Link
          href="/study"
          className="rounded-xl border border-zinc-200 bg-white p-6 transition hover:border-indigo-300 hover:shadow-sm dark:border-zinc-800 dark:bg-zinc-950"
        >
          <h2 className="font-medium">AI 질문</h2>
          <p className="mt-1 text-sm text-zinc-500">올린 자료에 대해 질문하면 근거와 출처(문서·페이지)와 함께 답합니다.</p>
        </Link>
        <Link
          href="/wrong-notes"
          className="rounded-xl border border-zinc-200 bg-white p-6 transition hover:border-indigo-300 hover:shadow-sm dark:border-zinc-800 dark:bg-zinc-950 sm:col-span-2"
        >
          <h2 className="font-medium">오답 노트</h2>
          <p className="mt-1 text-sm text-zinc-500">퀴즈에서 틀린 문제를 모아 다시 풀고, 맞히면 해결됨으로 옮깁니다.</p>
        </Link>
        <div className="rounded-xl border border-dashed border-zinc-300 p-6 text-sm text-zinc-500 dark:border-zinc-700 sm:col-span-2">
          학습 분석은 곧 이 화면에 연결됩니다.
        </div>
      </div>
    </AppShell>
  );
}
