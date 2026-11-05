import { redirect } from "next/navigation";

export default function Home() {
  // 로그인 여부 판단은 proxy.ts(쿠키 유무)와 각 페이지(/auth/me)에서 처리
  redirect("/dashboard");
}
