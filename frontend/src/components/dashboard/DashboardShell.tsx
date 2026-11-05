"use client";

import { useUser } from "@/hooks/useUser";

export function DashboardShell() {
  const { user, logout } = useUser();

  return (
    <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-10">
      <header className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold tracking-tight">대시보드</h1>
        <div className="flex items-center gap-3 text-sm">
          <span className="text-zinc-500">{user ? `${user.nickname} 님` : ""}</span>
          <button
            onClick={logout}
            className="rounded-lg border border-zinc-300 px-3 py-1.5 hover:bg-zinc-100 dark:border-zinc-700 dark:hover:bg-zinc-900"
          >
            로그아웃
          </button>
        </div>
      </header>
      <p className="mt-8 rounded-xl border border-dashed border-zinc-300 p-8 text-center text-sm text-zinc-500 dark:border-zinc-700">
        자료 업로드, AI 학습, 분석 기능이 이 화면에 순서대로 연결됩니다.
      </p>
    </main>
  );
}
