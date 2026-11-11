"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import type { RetryResult, WrongNoteList, WrongState } from "@/types";

export function useWrongNotes(state: WrongState, concept: string) {
  const router = useRouter();
  const [version, setVersion] = useState(0); // 다시 풀이한 뒤 목록을 새로 불러오기 위한 값
  const key = `${state}|${concept}|${version}`;
  const [loaded, setLoaded] = useState<{ key: string; data: WrongNoteList } | null>(null);
  const [failed, setFailed] = useState<{ key: string; message: string } | null>(null);

  useEffect(() => {
    let alive = true;
    const qs = new URLSearchParams({ state });
    if (concept) qs.set("concept", concept);
    api<WrongNoteList>(`/wrong-notes?${qs}`)
      .then((data) => {
        if (alive) setLoaded({ key, data });
      })
      .catch((err) => {
        if (!alive) return;
        if (err instanceof ApiError && err.status === 401) router.replace("/login");
        else setFailed({ key, message: err instanceof ApiError ? err.message : "서버에 연결할 수 없습니다." });
      });
    return () => {
      alive = false;
    };
  }, [state, concept, key, router]);

  const retry = useCallback(async (answers: { question_id: string; selected: number }[]) => {
    const r = await api<RetryResult>("/wrong-notes/retry", { method: "POST", body: JSON.stringify({ answers }) });
    setVersion((v) => v + 1);
    return r;
  }, []);

  return {
    data: loaded?.data ?? null, // 필터를 바꾸는 동안에는 이전 목록을 그대로 보여준다
    loading: loaded?.key !== key && failed?.key !== key,
    error: failed?.key === key ? failed.message : null,
    retry,
  };
}
