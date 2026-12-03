"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { AuthLayout } from "@/components/common/AuthLayout";
import { errorCls, inputCls as input, noticeCls, primaryBtn } from "@/components/common/formStyles";
import { RecoveryCodeBox } from "@/components/common/RecoveryCodeBox";
import { api, ApiError, warmUpServer } from "@/lib/api";
import type { RecoveryCodeResult } from "@/types";

type Mode = "email" | "code";

export function ForgotPasswordView() {
  const [mode, setMode] = useState<Mode>("code");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [newCode, setNewCode] = useState<string | null>(null);
  // 메일 발송이 설정되지 않은 서버에서는 이메일 방법을 숨기고 복구 코드만 보여 준다 (기본은 숨김)
  const [emailEnabled, setEmailEnabled] = useState(false);

  useEffect(() => {
    warmUpServer();
    api<{ email_reset: boolean }>("/auth/features")
      .then((f) => {
        if (f.email_reset) {
          setEmailEnabled(true);
          setMode("email");
        }
      })
      .catch(() => {});
  }, []);

  function switchMode(m: Mode) {
    setMode(m);
    setError(null);
    setNotice(null);
  }

  async function onEmail(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    setPending(true);
    const email = String(new FormData(e.currentTarget).get("email") ?? "");
    try {
      const res = await api<{ message: string }>("/auth/forgot-password", {
        method: "POST",
        body: JSON.stringify({ email }),
      });
      setNotice(res.message);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "네트워크 오류가 발생했습니다.");
    } finally {
      setPending(false);
    }
  }

  async function onCode(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    setPending(true);
    const f = new FormData(e.currentTarget);
    try {
      const res = await api<RecoveryCodeResult>("/auth/reset-with-recovery", {
        method: "POST",
        body: JSON.stringify({
          email: f.get("email"),
          recovery_code: f.get("recovery_code"),
          new_password: f.get("new_password"),
        }),
      });
      setNewCode(res.recovery_code);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "네트워크 오류가 발생했습니다.");
    } finally {
      setPending(false);
    }
  }

  if (newCode) {
    return (
      <AuthLayout subtitle="비밀번호를 바꿨어요.">
        <div className="mt-6 space-y-4">
          <p className="text-sm">
            방금 쓴 복구 코드는 폐기됐어요. <b>새 복구 코드</b>를 보관해 주세요. (지금이 아니면 다시 볼 수 없습니다)
          </p>
          <RecoveryCodeBox code={newCode} />
          <Link href="/login" className={`${primaryBtn} block text-center`}>
            새 비밀번호로 로그인
          </Link>
        </div>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout subtitle="비밀번호를 잊으셨나요? 아래 방법으로 다시 설정할 수 있어요.">
      {emailEnabled && (
      <div role="tablist" aria-label="찾는 방법" className="mt-5 grid grid-cols-2 gap-1 rounded-lg border border-zinc-300 p-1 text-sm">
        {(
          [
            ["email", "이메일로 받기"],
            ["code", "복구 코드로"],
          ] as const
        ).map(([m, label]) => (
          <button
            key={m}
            type="button"
            role="tab"
            aria-selected={mode === m}
            onClick={() => switchMode(m)}
            className={`rounded-md px-2 py-1.5 ${mode === m ? "bg-indigo-600 font-medium text-white" : "hover:bg-zinc-100"}`}
          >
            {label}
          </button>
        ))}
      </div>
      )}

      {emailEnabled && mode === "email" ? (
        <form onSubmit={onEmail} className="mt-5 space-y-4">
          <p className="text-xs text-zinc-500">가입한 이메일로 재설정 링크를 보내 드려요. 링크는 30분 동안, 한 번만 쓸 수 있어요.</p>
          <label className="block text-sm">
            이메일
            <input name="email" type="email" required autoComplete="email" className={`${input} mt-1`} />
          </label>
          {notice && (
            <p role="status" className={noticeCls}>
              {notice}
            </p>
          )}
          {error && (
            <p role="alert" className={errorCls}>
              {error}
            </p>
          )}
          <button type="submit" disabled={pending} className={primaryBtn}>
            {pending ? "보내는 중…" : "재설정 링크 보내기"}
          </button>
        </form>
      ) : (
        <form onSubmit={onCode} className="mt-5 space-y-4">
          <p className="text-xs text-zinc-500">가입할 때 받은 복구 코드(XXXX-XXXX-XXXX-XXXX)를 입력하세요.</p>
          <label className="block text-sm">
            이메일
            <input name="email" type="email" required autoComplete="email" className={`${input} mt-1`} />
          </label>
          <label className="block text-sm">
            복구 코드
            <input name="recovery_code" required autoComplete="off" spellCheck={false} className={`${input} mt-1 font-mono`} />
          </label>
          <label className="block text-sm">
            새 비밀번호
            <input name="new_password" type="password" required minLength={8} autoComplete="new-password" className={`${input} mt-1`} />
            <span className="mt-1 block text-xs text-zinc-500">8자 이상</span>
          </label>
          {error && (
            <p role="alert" className={errorCls}>
              {error}
            </p>
          )}
          <button type="submit" disabled={pending} className={primaryBtn}>
            {pending ? "처리 중…" : "비밀번호 다시 설정"}
          </button>
        </form>
      )}

      <p className="mt-6 text-center text-sm text-zinc-500">
        <Link href="/login" className="font-medium text-indigo-600">
          ← 로그인으로 돌아가기
        </Link>
      </p>
    </AuthLayout>
  );
}
