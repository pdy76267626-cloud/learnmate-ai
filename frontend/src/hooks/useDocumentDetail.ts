"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import type { DocumentDetail } from "@/types";

const POLL_MS = 2000;

export function useDocumentDetail(id: string) {
  const router = useRouter();
  const [doc, setDoc] = useState<DocumentDetail | null>(null);
  const [notFound, setNotFound] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const alive = useRef(true);

  const handleError = useCallback(
    (err: unknown) => {
      if (err instanceof ApiError && err.status === 401) {
        router.replace("/login");
        return;
      }
      if (err instanceof ApiError && err.status === 404) {
        setNotFound(true);
        return;
      }
      setError(err instanceof ApiError ? err.message : "서버에 연결할 수 없습니다.");
    },
    [router],
  );

  const load = useCallback(() => {
    api<DocumentDetail>(`/documents/${id}`)
      .then((d) => {
        if (!alive.current) return;
        setDoc(d);
        setError(null);
      })
      .catch((err) => {
        if (alive.current) handleError(err);
      });
  }, [id, handleError]);

  useEffect(() => {
    alive.current = true;
    load();
    return () => {
      alive.current = false;
    };
  }, [load]);

  // 요약이 만들어지는 동안에만 폴링
  const summarizing = doc?.summary_status === "processing";
  useEffect(() => {
    if (!summarizing) return;
    const t = setInterval(load, POLL_MS);
    return () => clearInterval(t);
  }, [summarizing, load]);

  const requestSummary = useCallback(async () => {
    setError(null);
    try {
      const d = await api<DocumentDetail>(`/documents/${id}/summary`, { method: "POST" });
      if (alive.current) setDoc(d);
    } catch (err) {
      handleError(err);
    }
  }, [id, handleError]);

  return { doc, notFound, error, requestSummary };
}
