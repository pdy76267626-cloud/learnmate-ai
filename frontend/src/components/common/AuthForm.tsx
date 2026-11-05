"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { api, ApiError } from "@/lib/api";
import type { User } from "@/types";

export function AuthForm({ mode }: { mode: "login" | "signup" }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const isSignup = mode === "signup";

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    setPending(true);
    const form = new FormData(e.currentTarget);
    const body = Object.fromEntries(form.entries());
    try {
      await api<User>(isSignup ? "/auth/signup" : "/auth/login", {
        method: "POST",
        body: JSON.stringify(body),
      });
      router.replace("/dashboard");
      router.refresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "네트워크 오류가 발생했습니다.");
      setPending(false);
    }
  }

  const input =
    "w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-200 dark:border-zinc-700 dark:bg-zinc-900";

  return (
    <main className="flex flex-1 items-center justify-center bg-zinc-50 px-4 py-12 dark:bg-black">
      <div className="w-full max-w-sm rounded-2xl border border-zinc-200 bg-white p-8 shadow-sm dark:border-zinc-800 dark:bg-zinc-950">
        <h1 className="text-2xl font-semibold tracking-tight">LearnMate AI</h1>
        <p className="mt-1 text-sm text-zinc-500">
          {isSignup ? "계정을 만들고 학습을 시작하세요." : "다시 오신 것을 환영합니다."}
        </p>

        <form onSubmit={onSubmit} className="mt-6 space-y-4">
          {isSignup && (
            <label className="block text-sm">
              닉네임
              <input name="nickname" required maxLength={50} className={`${input} mt-1`} />
            </label>
          )}
          <label className="block text-sm">
            이메일
            <input
              name="email"
              type="email"
              required
              autoComplete="email"
              className={`${input} mt-1`}
            />
          </label>
          <label className="block text-sm">
            비밀번호
            <input
              name="password"
              type="password"
              required
              minLength={isSignup ? 8 : undefined}
              autoComplete={isSignup ? "new-password" : "current-password"}
              className={`${input} mt-1`}
            />
            {isSignup && <span className="mt-1 block text-xs text-zinc-500">8자 이상</span>}
          </label>

          {error && (
            <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 dark:bg-red-950 dark:text-red-300">
              {error}
            </p>
          )}

          <button
            type="submit"
            disabled={pending}
            className="w-full rounded-lg bg-indigo-600 py-2 text-sm font-medium text-white transition hover:bg-indigo-700 disabled:opacity-60"
          >
            {pending ? "처리 중…" : isSignup ? "회원가입" : "로그인"}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-zinc-500">
          {isSignup ? (
            <>
              이미 계정이 있나요?{" "}
              <Link href="/login" className="font-medium text-indigo-600">
                로그인
              </Link>
            </>
          ) : (
            <>
              처음이신가요?{" "}
              <Link href="/signup" className="font-medium text-indigo-600">
                회원가입
              </Link>
            </>
          )}
        </p>
      </div>
    </main>
  );
}
