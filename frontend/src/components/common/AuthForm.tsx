"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { AuthLayout } from "@/components/common/AuthLayout";
import { errorCls, inputCls as input, primaryBtn } from "@/components/common/formStyles";
import { RecoveryCodeBox } from "@/components/common/RecoveryCodeBox";
import { api, ApiError, warmUpServer } from "@/lib/api";
import type { SignupResult, User } from "@/types";

export function AuthForm({ mode }: { mode: "login" | "signup" }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [recoveryCode, setRecoveryCode] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const isSignup = mode === "signup";

  // 이메일·비밀번호를 입력하는 동안 잠든 서버를 미리 깨운다
  useEffect(() => {
    warmUpServer();
  }, []);

  function goToApp() {
    router.replace("/dashboard");
    router.refresh();
  }

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    setPending(true);
    const form = new FormData(e.currentTarget);
    const body = Object.fromEntries(form.entries());
    try {
      if (isSignup) {
        const res = await api<SignupResult>("/auth/signup", { method: "POST", body: JSON.stringify(body) });
        setRecoveryCode(res.recovery_code); // 복구 코드를 보여 준 뒤 이동한다
        setPending(false);
        return;
      }
      await api<User>("/auth/login", { method: "POST", body: JSON.stringify(body) });
      goToApp();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "네트워크 오류가 발생했습니다.");
      setPending(false);
    }
  }

  if (recoveryCode) {
    return (
      <AuthLayout subtitle="가입이 완료됐어요. 마지막으로 복구 코드를 보관해 주세요.">
        <div className="mt-6 space-y-4">
          <p className="text-sm">
            비밀번호를 잊었을 때 <b>이 코드와 가입 이메일</b>로 비밀번호를 다시 설정할 수 있어요. 서버에는 암호화된 형태로만
            저장되어서 <b>지금이 아니면 다시 볼 수 없습니다.</b>
          </p>
          <RecoveryCodeBox code={recoveryCode} />
          <label className="flex items-start gap-2 text-sm">
            <input type="checkbox" checked={saved} onChange={(e) => setSaved(e.target.checked)} className="mt-1" />
            <span>코드를 안전한 곳에 보관했어요</span>
          </label>
          <button type="button" disabled={!saved} onClick={goToApp} className={primaryBtn}>
            시작하기
          </button>
          <p className="text-xs text-zinc-500">
            나중에 &lsquo;계정&rsquo; 화면에서 새 코드를 만들 수 있고, 새로 만들면 이전 코드는 쓸 수 없게 돼요.
          </p>
        </div>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout subtitle={isSignup ? "계정을 만들고 학습을 시작하세요." : "다시 오신 것을 환영합니다."}>
      <form onSubmit={onSubmit} className="mt-6 space-y-4">
        {isSignup && (
          <label className="block text-sm">
            닉네임
            <input name="nickname" required maxLength={50} className={`${input} mt-1`} />
          </label>
        )}
        <label className="block text-sm">
          이메일
          <input name="email" type="email" required autoComplete="email" className={`${input} mt-1`} />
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
          <p role="alert" className={errorCls}>
            {error}
          </p>
        )}

        <button type="submit" disabled={pending} className={primaryBtn}>
          {pending ? "처리 중…" : isSignup ? "회원가입" : "로그인"}
        </button>
      </form>

      <div className="mt-6 space-y-1 text-center text-sm text-zinc-500">
        {!isSignup && (
          <p>
            <Link href="/forgot-password" className="font-medium text-indigo-600">
              비밀번호를 잊으셨나요?
            </Link>
          </p>
        )}
        <p>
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
    </AuthLayout>
  );
}
