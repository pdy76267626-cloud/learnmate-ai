"use client";

import { useState } from "react";
import type { SessionItem } from "@/types";

type Props = {
  sessions: SessionItem[] | null;
  activeId: string | null;
  busy: boolean;
  onNew: () => void;
  onOpen: (id: string) => void;
  onDelete: (id: string) => void;
};

function Row({
  s,
  active,
  busy,
  onOpen,
  onDelete,
}: {
  s: SessionItem;
  active: boolean;
  busy: boolean;
  onOpen: () => void;
  onDelete: () => void;
}) {
  const [confirming, setConfirming] = useState(false);
  return (
    <li
      className={`group flex items-center gap-1 rounded-lg px-2 py-1.5 text-sm ${
        active ? "bg-indigo-50 dark:bg-indigo-950" : "hover:bg-zinc-100 dark:hover:bg-zinc-900"
      }`}
    >
      <button
        onClick={onOpen}
        disabled={busy}
        aria-current={active ? "true" : undefined}
        className="min-w-0 flex-1 truncate text-left disabled:opacity-60"
        title={s.title}
      >
        {s.title}
      </button>
      {confirming ? (
        <span className="flex shrink-0 gap-1 text-xs">
          <button onClick={onDelete} className="rounded bg-red-600 px-1.5 py-0.5 text-white">
            삭제
          </button>
          <button onClick={() => setConfirming(false)} className="rounded border border-zinc-300 px-1.5 py-0.5 dark:border-zinc-700">
            취소
          </button>
        </span>
      ) : (
        <button
          onClick={() => setConfirming(true)}
          disabled={busy}
          aria-label={`${s.title} 대화 삭제`}
          className="shrink-0 rounded px-1.5 text-zinc-400 hover:text-red-600 focus:text-red-600 disabled:opacity-40 md:opacity-0 md:group-hover:opacity-100 md:focus:opacity-100"
        >
          ✕
        </button>
      )}
    </li>
  );
}

export function SessionList({ sessions, activeId, busy, onNew, onOpen, onDelete }: Props) {
  return (
    <div className="flex h-full flex-col">
      <button
        onClick={onNew}
        disabled={busy}
        className="m-3 rounded-lg border border-indigo-300 px-3 py-2 text-sm font-medium text-indigo-700 hover:bg-indigo-50 disabled:opacity-50 dark:border-indigo-800 dark:text-indigo-300 dark:hover:bg-indigo-950"
      >
        + 새 대화
      </button>
      <div className="flex-1 overflow-y-auto px-2 pb-3">
        {sessions === null ? (
          <div aria-busy className="space-y-2 px-1">
            {[0, 1, 2].map((i) => (
              <div key={i} className="h-8 animate-pulse rounded-lg bg-zinc-100 dark:bg-zinc-900" />
            ))}
          </div>
        ) : sessions.length === 0 ? (
          <p className="px-3 py-4 text-center text-xs text-zinc-500">아직 대화가 없습니다</p>
        ) : (
          <ul className="space-y-0.5">
            {sessions.map((s) => (
              <Row
                key={s.id}
                s={s}
                active={s.id === activeId}
                busy={busy}
                onOpen={() => onOpen(s.id)}
                onDelete={() => onDelete(s.id)}
              />
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
