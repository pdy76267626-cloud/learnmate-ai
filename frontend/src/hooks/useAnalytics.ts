"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import type { Advice, Stats } from "@/types";

/** includeAdvice=false 면 통계만 불러온다 (대시보드 요약용). */
export function useAnalytics(includeAdvice = true) {
  const router = useRouter();
  const [stats, setStats] = useState<Stats | null>(null);
  const [advice, setAdvice] = useState<Advice | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    const fail = (err: unknown) => {
      if (!alive) return;
      if (err instanceof ApiError && err.status === 401) router.replace("/login");
      else setError(err instanceof ApiError ? err.message : "서버에 연결할 수 없습니다.");
    };
    api<Stats>("/analytics/stats")
      .then((s) => alive && setStats(s))
      .catch(fail);
    if (includeAdvice) {
      api<Advice | null>("/analytics/advice")
        .then((a) => alive && setAdvice(a))
        .catch(() => {}); // 조언을 못 불러와도 통계는 보여준다
    }
    return () => {
      alive = false;
    };
  }, [includeAdvice, router]);

  // 실패는 호출한 화면이 메시지를 보여줄 수 있게 예외를 그대로 던진다
  const generateAdvice = useCallback(async () => {
    const a = await api<Advice>("/analytics/advice", { method: "POST" });
    setAdvice(a);
    return a;
  }, []);

  return { stats, advice, error, generateAdvice };
}
