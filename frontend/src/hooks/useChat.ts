"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import type { ChatMessage, ChatReply, SessionItem } from "@/types";

type SessionDetail = { id: string; title: string; messages: ChatMessage[] };

export function useChat() {
  const router = useRouter();
  const [sessions, setSessions] = useState<SessionItem[] | null>(null);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [opening, setOpening] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const alive = useRef(true);

  const fail = useCallback(
    (err: unknown) => {
      if (!alive.current) return;
      if (err instanceof ApiError && err.status === 401) {
        router.replace("/login");
        return;
      }
      setError(err instanceof ApiError ? err.message : "서버에 연결할 수 없습니다.");
    },
    [router],
  );

  const loadSessions = useCallback(() => {
    api<SessionItem[]>("/ai/sessions")
      .then((list) => alive.current && setSessions(list))
      .catch(fail);
  }, [fail]);

  useEffect(() => {
    alive.current = true;
    loadSessions();
    return () => {
      alive.current = false;
    };
  }, [loadSessions]);

  const newChat = useCallback(() => {
    setActiveId(null);
    setMessages([]);
    setError(null);
  }, []);

  const open = useCallback(
    (id: string) => {
      setOpening(true);
      setError(null);
      api<SessionDetail>(`/ai/sessions/${id}`)
        .then((d) => {
          if (!alive.current) return;
          setActiveId(d.id);
          setMessages(d.messages);
        })
        .catch(fail)
        .finally(() => alive.current && setOpening(false));
    },
    [fail],
  );

  const remove = useCallback(
    async (id: string) => {
      try {
        await api(`/ai/sessions/${id}`, { method: "DELETE" });
        setSessions((prev) => prev?.filter((s) => s.id !== id) ?? prev);
        if (activeId === id) {
          setActiveId(null);
          setMessages([]);
        }
      } catch (err) {
        fail(err);
      }
    },
    [activeId, fail],
  );

  /** 성공하면 true. 실패하면 낙관적으로 추가한 질문을 되돌리고 false (호출한 쪽이 입력을 복원한다). */
  const send = useCallback(
    async (question: string, documentIds: string[]): Promise<boolean> => {
      const tempId = `tmp-${Date.now()}`;
      setError(null);
      setSending(true);
      setMessages((prev) => [
        ...prev,
        { id: tempId, role: "user", content: question, status: null, sources: [] },
      ]);
      try {
        const reply = await api<ChatReply>("/ai/chat", {
          method: "POST",
          body: JSON.stringify({
            question,
            session_id: activeId ?? undefined,
            document_ids: documentIds.length ? documentIds : undefined,
          }),
        });
        if (!alive.current) return true;
        setActiveId(reply.session_id);
        setMessages((prev) => [
          ...prev,
          {
            id: `a-${tempId}`,
            role: "assistant",
            content: reply.answer,
            status: reply.status,
            sources: reply.sources,
          },
        ]);
        loadSessions();
        return true;
      } catch (err) {
        if (alive.current) setMessages((prev) => prev.filter((m) => m.id !== tempId));
        fail(err);
        return false;
      } finally {
        if (alive.current) setSending(false);
      }
    },
    [activeId, fail, loadSessions],
  );

  return { sessions, activeId, messages, opening, sending, error, newChat, open, remove, send };
}
