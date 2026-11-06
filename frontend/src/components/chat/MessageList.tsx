"use client";

import { useEffect, useRef } from "react";
import type { ChatMessage, Source } from "@/types";

function Sources({ sources }: { sources: Source[] }) {
  if (sources.length === 0) return null;
  return (
    <div className="mt-3 border-t border-zinc-200 pt-2 dark:border-zinc-700">
      <p className="text-xs font-medium text-zinc-500">출처</p>
      <ul className="mt-1 space-y-1">
        {sources.map((s, i) => (
          <li key={`${s.document_id}-${i}`}>
            <details className="group rounded-md bg-zinc-50 px-2 py-1 text-xs dark:bg-zinc-900">
              <summary className="cursor-pointer select-none text-zinc-700 dark:text-zinc-300">
                <span className="font-medium">{s.title}</span>
                {s.page ? <span className="text-zinc-500"> · {s.page}페이지</span> : null}
              </summary>
              <p className="mt-1 whitespace-pre-wrap text-zinc-500">{s.snippet}</p>
            </details>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Bubble({ m }: { m: ChatMessage }) {
  if (m.role === "user") {
    return (
      <div className="flex justify-end">
        <p className="max-w-[85%] whitespace-pre-wrap break-words rounded-2xl rounded-br-sm bg-indigo-600 px-4 py-2 text-sm text-white">
          {m.content}
        </p>
      </div>
    );
  }
  const notice = m.status === "no_evidence" || m.status === "no_documents";
  return (
    <div className="flex justify-start">
      <div
        className={`max-w-[85%] rounded-2xl rounded-bl-sm px-4 py-3 text-sm ${
          notice
            ? "border border-amber-300 bg-amber-50 text-amber-900 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-200"
            : "border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-950"
        }`}
      >
        {notice && <p className="mb-1 text-xs font-semibold">자료에서 근거를 찾지 못했어요</p>}
        <p className="whitespace-pre-wrap break-words">{m.content}</p>
        <Sources sources={m.sources} />
      </div>
    </div>
  );
}

export function MessageList({
  messages,
  sending,
  opening,
}: {
  messages: ChatMessage[];
  sending: boolean;
  opening: boolean;
}) {
  const boxRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = boxRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messages.length, sending, opening]);

  return (
    <div ref={boxRef} className="flex-1 space-y-4 overflow-y-auto px-4 py-5" aria-live="polite">
      {opening ? (
        <div aria-busy className="space-y-3">
          <div className="ml-auto h-10 w-2/3 animate-pulse rounded-2xl bg-zinc-100 dark:bg-zinc-900" />
          <div className="h-16 w-3/4 animate-pulse rounded-2xl bg-zinc-100 dark:bg-zinc-900" />
        </div>
      ) : messages.length === 0 ? (
        <div className="flex h-full flex-col items-center justify-center text-center text-sm text-zinc-500">
          <p className="font-medium text-zinc-700 dark:text-zinc-300">올린 자료에 대해 질문해 보세요</p>
          <p className="mt-1">답변은 자료의 내용만 근거로 하고, 사용한 문서와 페이지를 함께 보여줍니다.</p>
        </div>
      ) : (
        messages.map((m) => <Bubble key={m.id} m={m} />)
      )}
      {sending && (
        <div className="flex justify-start">
          <p className="rounded-2xl rounded-bl-sm border border-zinc-200 bg-white px-4 py-3 text-sm text-zinc-500 dark:border-zinc-800 dark:bg-zinc-950">
            자료를 찾아 답변을 만드는 중…
          </p>
        </div>
      )}
    </div>
  );
}
