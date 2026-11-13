"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import type { DocumentItem } from "@/types";

const POLL_MS = 2500;

export function useDocuments() {
  const router = useRouter();
  const [docs, setDocs] = useState<DocumentItem[] | null>(null);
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

  // 조회(순수)와 상태 반영을 분리: effect 본문에서 setState를 직접 호출하지 않는다
  const load = useCallback(() => {
    api<DocumentItem[]>("/documents")
      .then((list) => {
        if (!alive.current) return;
        setDocs(list);
        setError(null);
      })
      .catch((err) => {
        if (alive.current) handleError(err);
      });
  }, [handleError]);

  useEffect(() => {
    alive.current = true;
    load();
    return () => {
      alive.current = false;
    };
  }, [load]);

  // 처리 중인 문서가 있는 동안에만 폴링
  const hasProcessing = docs?.some((d) => d.status === "processing") ?? false;
  useEffect(() => {
    if (!hasProcessing) return;
    const t = setInterval(load, POLL_MS);
    return () => clearInterval(t);
  }, [hasProcessing, load]);

  const upload = useCallback(
    async (file: File, subject: string) => {
      const form = new FormData();
      form.append("file", file);
      form.append("subject", subject);
      const created = await api<DocumentItem>("/documents/upload", { method: "POST", body: form });
      setDocs((prev) => [created, ...(prev ?? [])]);
      return created;
    },
    [],
  );

  const remove = useCallback(
    async (id: string) => {
      try {
        await api(`/documents/${id}`, { method: "DELETE" });
        setDocs((prev) => prev?.filter((d) => d.id !== id) ?? prev);
      } catch (err) {
        handleError(err);
      }
    },
    [handleError],
  );

  // 실패한 자료를 삭제·재업로드 없이 같은 원본으로 다시 처리한다
  const retry = useCallback(
    async (id: string) => {
      try {
        const updated = await api<DocumentItem>(`/documents/${id}/retry`, { method: "POST" });
        setDocs((prev) => prev?.map((d) => (d.id === id ? updated : d)) ?? prev);
        setError(null);
      } catch (err) {
        handleError(err);
        // 서버 쪽 상태(이미 처리 중, 다시 처리 불가 등)에 맞게 목록만 갱신한다 (오류 문구는 유지)
        api<DocumentItem[]>("/documents")
          .then((list) => alive.current && setDocs(list))
          .catch(() => {});
      }
    },
    [handleError],
  );

  return { docs, error, upload, remove, retry, refresh: load };
}
