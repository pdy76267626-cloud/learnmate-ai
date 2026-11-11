"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import type { Difficulty, QuizItem } from "@/types";

const POLL_MS = 2000;

export function useQuizzes(documentId: string) {
  const router = useRouter();
  const [quizzes, setQuizzes] = useState<QuizItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const alive = useRef(true);

  const handleError = useCallback(
    (err: unknown) => {
      if (err instanceof ApiError && err.status === 401) {
        router.replace("/login");
        return;
      }
      setError(err instanceof ApiError ? err.message : "서버에 연결할 수 없습니다.");
    },
    [router],
  );

  const load = useCallback(() => {
    api<QuizItem[]>(`/quizzes?document_id=${documentId}`)
      .then((list) => {
        if (!alive.current) return;
        setQuizzes(list);
        setError(null);
      })
      .catch((err) => {
        if (alive.current) handleError(err);
      });
  }, [documentId, handleError]);

  useEffect(() => {
    alive.current = true;
    load();
    return () => {
      alive.current = false;
    };
  }, [load]);

  // 만드는 중인 퀴즈가 있는 동안에만 폴링
  const generating = quizzes?.some((q) => q.status === "generating") ?? false;
  useEffect(() => {
    if (!generating) return;
    const t = setInterval(load, POLL_MS);
    return () => clearInterval(t);
  }, [generating, load]);

  // 생성/삭제 실패는 호출한 쪽이 메시지를 보여줄 수 있게 예외를 그대로 던진다
  const generate = useCallback(
    async (count: number, difficulty: Difficulty) => {
      const q = await api<QuizItem>("/quizzes/generate", {
        method: "POST",
        body: JSON.stringify({ document_id: documentId, count, difficulty }),
      });
      setQuizzes((prev) => [q, ...(prev ?? [])]);
    },
    [documentId],
  );

  const remove = useCallback(async (id: string) => {
    await api(`/quizzes/${id}`, { method: "DELETE" });
    setQuizzes((prev) => prev?.filter((x) => x.id !== id) ?? prev);
  }, []);

  return { quizzes, error, generate, remove };
}
