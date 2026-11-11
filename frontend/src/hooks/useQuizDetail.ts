"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import type { QuizDetail } from "@/types";

const POLL_MS = 2000;

export function useQuizDetail(id: string) {
  const router = useRouter();
  const [quiz, setQuiz] = useState<QuizDetail | null>(null);
  const [notFound, setNotFound] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const alive = useRef(true);

  const load = useCallback(() => {
    api<QuizDetail>(`/quizzes/${id}`)
      .then((q) => {
        if (!alive.current) return;
        setQuiz(q);
        setError(null);
      })
      .catch((err) => {
        if (!alive.current) return;
        if (err instanceof ApiError && err.status === 401) router.replace("/login");
        else if (err instanceof ApiError && err.status === 404) setNotFound(true);
        else setError(err instanceof ApiError ? err.message : "서버에 연결할 수 없습니다.");
      });
  }, [id, router]);

  useEffect(() => {
    alive.current = true;
    load();
    return () => {
      alive.current = false;
    };
  }, [load]);

  const generating = quiz?.status === "generating";
  useEffect(() => {
    if (!generating) return;
    const t = setInterval(load, POLL_MS);
    return () => clearInterval(t);
  }, [generating, load]);

  return { quiz, notFound, error };
}
