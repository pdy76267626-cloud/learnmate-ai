"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { AuthLayout } from "@/components/common/AuthLayout";
import { errorCls, inputCls as input, noticeCls, primaryBtn } from "@/components/common/formStyles";
import { api, ApiError } from "@/lib/api";

export function ResetPasswordView() {
  const token = useSearchParams().get("token") ?? "";
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    const f = new FormData(e.currentTarget);
    if (f.get("new_password") !== f.get("confirm")) {
      setError("새 비밀번호가 서로 다릅니다.");
      return;
    }
    setPending(true);
    try {
      const res = await api<{ message: string }>("/auth/reset-password", {
        method: "POST",
        body: JSON.stringify({ token, new_password: f.get("new_password") }),
      });
      setDone(res.message);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "네트워크 오류가 발생했습니다.");
    } finally {
      setPending(false);
    }
  }

  if (done) {
    return (
      <AuthLayout subtitle="비밀번호를 바꿨어요.">
        <div className="mt-6 space-y-4">
          <p role="status" className={noticeCls}>
            {done}
          </p>
          <Link href="/login" className={`${primaryBtn} block text-center`}>
            로그인하기
          </Link>
        </div>
      </AuthLayout>
    );
  }

  if (!token) {
    return (
      <AuthLayout subtitle="재설정 링크가 올바르지 않아요.">
        <p className="mt-6 text-sm">메일에 있는 링크를 그대로 열어 주세요. 링크가 만료됐다면 다시 요청하면 됩니다.</p>
        <Link href="/forgot-password" className={`${primaryBtn} mt-6 block text-center`}>
          비밀번호 찾기로 이동
        </Link>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout subtitle="새 비밀번호를 정해 주세요.">
      <form onSubmit={onSubmit} className="mt-6 space-y-4">
        <label className="block text-sm">
          새 비밀번호
          <input name="new_password" type="password" required minLength={8} autoComplete="new-password" className={`${input} mt-1`} />
          <span className="mt-1 block text-xs text-zinc-500">8자 이상</span>
        </label>
        <label className="block text-sm">
          새 비밀번호 확인
          <input name="confirm" type="password" required minLength={8} autoComplete="new-password" className={`${input} mt-1`} />
        </label>
        {error && (
          <p role="alert" className={errorCls}>
            {error}{" "}
            {error.includes("만료") && (
              <Link href="/forgot-password" className="font-medium underline">
                다시 요청하기
              </Link>
            )}
          </p>
        )}
        <button type="submit" disabled={pending} className={primaryBtn}>
          {pending ? "처리 중…" : "비밀번호 바꾸기"}
        </button>
      </form>
    </AuthLayout>
  );
}
