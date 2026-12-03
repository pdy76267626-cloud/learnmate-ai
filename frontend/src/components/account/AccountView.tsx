"use client";

import { useState } from "react";
import { AppShell } from "@/components/common/AppShell";
import { errorCls, inputCls as input, noticeCls } from "@/components/common/formStyles";
import { RecoveryCodeBox } from "@/components/common/RecoveryCodeBox";
import { useUser } from "@/hooks/useUser";
import { api, ApiError } from "@/lib/api";
import type { RecoveryCodeResult } from "@/types";

const btn =
  "rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60";
const card = "rounded-xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950";

function msg(err: unknown) {
  return err instanceof ApiError ? err.message : "네트워크 오류가 발생했습니다.";
}

export function AccountView() {
  const { user } = useUser();

  const [pwError, setPwError] = useState<string | null>(null);
  const [pwDone, setPwDone] = useState<string | null>(null);
  const [pwPending, setPwPending] = useState(false);

  const [codeError, setCodeError] = useState<string | null>(null);
  const [code, setCode] = useState<string | null>(null);
  const [codePending, setCodePending] = useState(false);

  async function changePassword(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setPwError(null);
    setPwDone(null);
    const form = e.currentTarget;
    const f = new FormData(form);
    if (f.get("new_password") !== f.get("confirm")) {
      setPwError("새 비밀번호가 서로 다릅니다.");
      return;
    }
    setPwPending(true);
    try {
      const res = await api<{ message: string }>("/auth/change-password", {
        method: "POST",
        body: JSON.stringify({ current_password: f.get("current_password"), new_password: f.get("new_password") }),
      });
      setPwDone(res.message);
      form.reset();
    } catch (err) {
      setPwError(msg(err));
    } finally {
      setPwPending(false);
    }
  }

  async function newCode(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setCodeError(null);
    setCode(null);
    const form = e.currentTarget;
    setCodePending(true);
    try {
      const res = await api<RecoveryCodeResult>("/auth/recovery-code", {
        method: "POST",
        body: JSON.stringify({ password: new FormData(form).get("password") }),
      });
      setCode(res.recovery_code);
      form.reset();
    } catch (err) {
      setCodeError(msg(err));
    } finally {
      setCodePending(false);
    }
  }

  return (
    <AppShell>
      <h1 className="text-3xl">계정</h1>
      <p className="mt-1 text-sm text-zinc-500">{user ? `${user.nickname} · ${user.email}` : " "}</p>

      <section aria-labelledby="pw-h" className={`${card} mt-6`}>
        <h2 id="pw-h" className="text-lg font-semibold">
          비밀번호 바꾸기
        </h2>
        <p className="mt-1 text-sm text-zinc-500">바꾸면 이 기기를 뺀 다른 기기의 로그인은 모두 풀려요.</p>
        <form onSubmit={changePassword} className="mt-4 max-w-sm space-y-3">
          <label className="block text-sm">
            현재 비밀번호
            <input name="current_password" type="password" required autoComplete="current-password" className={`${input} mt-1`} />
          </label>
          <label className="block text-sm">
            새 비밀번호 (8자 이상)
            <input name="new_password" type="password" required minLength={8} autoComplete="new-password" className={`${input} mt-1`} />
          </label>
          <label className="block text-sm">
            새 비밀번호 확인
            <input name="confirm" type="password" required minLength={8} autoComplete="new-password" className={`${input} mt-1`} />
          </label>
          {pwError && (
            <p role="alert" className={errorCls}>
              {pwError}
            </p>
          )}
          {pwDone && (
            <p role="status" className={noticeCls}>
              {pwDone}
            </p>
          )}
          <button type="submit" disabled={pwPending} className={btn}>
            {pwPending ? "바꾸는 중…" : "비밀번호 바꾸기"}
          </button>
        </form>
      </section>

      <section aria-labelledby="rc-h" className={`${card} mt-6`}>
        <h2 id="rc-h" className="text-lg font-semibold">
          복구 코드
        </h2>
        <p className="mt-1 text-sm text-zinc-500">
          비밀번호를 잊었을 때 이메일 대신 쓸 수 있는 코드예요. 새로 만들면 <b>이전 코드는 바로 쓸 수 없게</b> 됩니다. 코드는 만든
          직후 한 번만 볼 수 있어요.
        </p>
        <form onSubmit={newCode} className="mt-4 max-w-sm space-y-3">
          <label className="block text-sm">
            비밀번호 확인
            <input name="password" type="password" required autoComplete="current-password" className={`${input} mt-1`} />
          </label>
          {codeError && (
            <p role="alert" className={errorCls}>
              {codeError}
            </p>
          )}
          <button type="submit" disabled={codePending} className={btn}>
            {codePending ? "만드는 중…" : "복구 코드 새로 만들기"}
          </button>
        </form>
        {code && (
          <div className="mt-4 max-w-sm">
            <RecoveryCodeBox code={code} />
          </div>
        )}
      </section>
    </AppShell>
  );
}
