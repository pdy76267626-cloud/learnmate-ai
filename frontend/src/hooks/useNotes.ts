"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import type { Note } from "@/types";

export function useNotes(documentId: string) {
  const router = useRouter();
  const [notes, setNotes] = useState<Note[] | null>(null);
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

  useEffect(() => {
    alive.current = true;
    api<Note[]>(`/notes?document_id=${documentId}`)
      .then((list) => {
        if (alive.current) setNotes(list);
      })
      .catch((err) => {
        if (alive.current) handleError(err);
      });
    return () => {
      alive.current = false;
    };
  }, [documentId, handleError]);

  // 저장/수정/삭제는 실패 시 호출한 쪽(폼)이 메시지를 보여줄 수 있도록 예외를 그대로 던진다
  const create = useCallback(
    async (title: string, content: string, noteType: Note["note_type"] = "memo") => {
      const n = await api<Note>("/notes", {
        method: "POST",
        body: JSON.stringify({ document_id: documentId, title, content, note_type: noteType }),
      });
      setNotes((prev) => [n, ...(prev ?? [])]);
      return n;
    },
    [documentId],
  );

  const update = useCallback(async (id: string, title: string, content: string) => {
    const n = await api<Note>(`/notes/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ title, content }),
    });
    setNotes((prev) => prev?.map((x) => (x.id === id ? n : x)) ?? prev);
    return n;
  }, []);

  const remove = useCallback(async (id: string) => {
    await api(`/notes/${id}`, { method: "DELETE" });
    setNotes((prev) => prev?.filter((x) => x.id !== id) ?? prev);
  }, []);

  return { notes, error, create, update, remove };
}
