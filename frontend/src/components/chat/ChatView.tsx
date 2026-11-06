"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { AppShell } from "@/components/common/AppShell";
import { Composer } from "@/components/chat/Composer";
import { MessageList } from "@/components/chat/MessageList";
import { SessionList } from "@/components/chat/SessionList";
import { useChat } from "@/hooks/useChat";
import { api } from "@/lib/api";
import type { DocumentItem } from "@/types";

export function ChatView() {
  const chat = useChat();
  const [docs, setDocs] = useState<DocumentItem[] | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [showList, setShowList] = useState(false); // 모바일에서 대화 목록 펼침

  useEffect(() => {
    let alive = true;
    api<DocumentItem[]>("/documents")
      .then((list) => alive && setDocs(list.filter((d) => d.status === "completed")))
      .catch(() => alive && setDocs([]));
    return () => {
      alive = false;
    };
  }, []);

  // 삭제되어 사라진 문서가 선택 범위에 남아 있지 않게 정리
  const validSelected = useMemo(
    () => (docs ? selected.filter((id) => docs.some((d) => d.id === id)) : []),
    [docs, selected],
  );

  const noDocs = docs !== null && docs.length === 0;
  const busy = chat.sending || chat.opening;

  return (
    <AppShell>
      <div className="mb-4 flex items-center justify-between">
        <h1 className="text-2xl font-semibold tracking-tight">AI 질문</h1>
        <button
          onClick={() => setShowList((v) => !v)}
          className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm md:hidden dark:border-zinc-700"
          aria-expanded={showList}
        >
          대화 목록{chat.sessions ? ` (${chat.sessions.length})` : ""}
        </button>
      </div>

      <div className="flex h-[calc(100dvh-11rem)] min-h-[28rem] overflow-hidden rounded-xl border border-zinc-200 bg-zinc-50 dark:border-zinc-800 dark:bg-black">
        <aside
          className={`${showList ? "block" : "hidden"} w-full shrink-0 border-r border-zinc-200 bg-white md:block md:w-64 dark:border-zinc-800 dark:bg-zinc-950`}
        >
          <SessionList
            sessions={chat.sessions}
            activeId={chat.activeId}
            busy={busy}
            onNew={() => {
              chat.newChat();
              setShowList(false);
            }}
            onOpen={(id) => {
              chat.open(id);
              setShowList(false);
            }}
            onDelete={chat.remove}
          />
        </aside>

        <section className={`${showList ? "hidden" : "flex"} min-w-0 flex-1 flex-col md:flex`}>
          {noDocs ? (
            <div className="flex flex-1 flex-col items-center justify-center gap-3 p-6 text-center text-sm text-zinc-500">
              <p>질문할 수 있는 자료가 없습니다. 먼저 학습 자료를 올리고 처리가 끝나기를 기다려 주세요.</p>
              <Link
                href="/documents"
                className="rounded-lg bg-indigo-600 px-4 py-2 font-medium text-white hover:bg-indigo-700"
              >
                내 자료로 이동
              </Link>
            </div>
          ) : (
            <MessageList messages={chat.messages} sending={chat.sending} opening={chat.opening} />
          )}

          {chat.error && (
            <p
              role="alert"
              className="mx-3 mb-2 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 dark:bg-red-950 dark:text-red-300"
            >
              {chat.error}
            </p>
          )}

          <Composer
            docs={docs ?? []}
            selected={validSelected}
            onSelect={setSelected}
            sending={chat.sending}
            disabled={noDocs || docs === null || chat.opening}
            onSend={(q) => chat.send(q, validSelected)}
          />
        </section>
      </div>
    </AppShell>
  );
}
