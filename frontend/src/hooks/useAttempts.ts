"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import type { AttemptResult, AttemptSummary } from "@/types";

export function useAttempts(quizId: string) {
  const router = useRouter();
  const [attempts, setAttempts] = useState<AttemptSummary[] | null>(null);
  const alive = useRef(true);

  useEffect(() => {
    alive.current = true;
    api<AttemptSummary[]>(`/quizzes/${quizId}/attempts`)
      .then((list) => {
        if (alive.current) setAttempts(list);
      })
      .catch((err) => {
        if (!alive.current) return;
        if (err instanceof ApiError && err.status === 401) router.replace("/login");
        else setAttempts([]); // 기록을 못 불러와도 풀이 자체는 가능해야 한다
      });
    return () => {
      alive.current = false;
    };
  }, [quizId, router]);

  // 제출/조회 실패는 호출한 화면이 메시지를 보여줄 수 있게 예외를 그대로 던진다
  const submit = useCallback(
    async (answers: { question_id: string; selected: number }[]) => {
      const r = await api<AttemptResult>(`/quizzes/${quizId}/attempts`, {
        method: "POST",
        body: JSON.stringify({ answers }),
      });
      setAttempts((prev) => [
        { id: r.id, quiz_id: r.quiz_id, score: r.score, total: r.total, submitted_at: r.submitted_at },
        ...(prev ?? []),
      ]);
      return r;
    },
    [quizId],
  );

  const open = useCallback((id: string) => api<AttemptResult>(`/quizzes/attempts/${id}`), []);

  return { attempts, submit, open };
}
