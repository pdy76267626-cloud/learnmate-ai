import type { Metadata } from "next";
import { Suspense } from "react";
import { ResetPasswordView } from "@/components/account/ResetPasswordView";

// 주소에 재설정 토큰이 들어 있으므로 다른 사이트로 주소가 새어 나가지 않게 한다
export const metadata: Metadata = { referrer: "no-referrer", robots: { index: false } };

export default function ResetPasswordPage() {
  return (
    <Suspense>
      <ResetPasswordView />
    </Suspense>
  );
}
