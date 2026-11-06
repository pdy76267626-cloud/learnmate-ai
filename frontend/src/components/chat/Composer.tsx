"use client";

import { useState } from "react";
import { MAX_QUESTION_CHARS } from "@/types";
import type { DocumentItem } from "@/types";

type Props = {
  docs: DocumentItem[];
  selected: string[];
  onSelect: (ids: string[]) => void;
  sending: boolean;
  disabled: boolean;
  onSend: (question: string) => Promise<boolean>;
};

export function Composer({ docs, selected, onSelect, sending, disabled, onSend }: Props) {
  const [draft, setDraft] = useState("");
  const text = draft.trim();
  const canSend = !!text && text.length <= MAX_QUESTION_CHARS && !sending && !disabled;

  async function submit() {
    if (!canSend) return;
    setDraft("");
    const ok = await onSend(text);
    if (!ok) setDraft(text); // 실패하면 입력을 되돌려 다시 보낼 수 있게
  }

  const toggle = (id: string) =>
    onSelect(selected.includes(id) ? selected.filter((x) => x !== id) : [...selected, id]);

  return (
    <div className="border-t border-zinc-200 p-3 dark:border-zinc-800">
      {docs.length > 0 && (
        <details className="mb-2 text-xs">
          <summary className="cursor-pointer select-none text-zinc-500">
            질문 범위: {selected.length === 0 ? "전체 자료" : `선택한 자료 ${selected.length}개`}
          </summary>
          <div className="mt-2 max-h-32 space-y-1 overflow-y-auto rounded-lg border border-zinc-200 p-2 dark:border-zinc-800">
            <label className="flex items-center gap-2">
              <input type="radio" checked={selected.length === 0} onChange={() => onSelect([])} />
              전체 자료
            </label>
            {docs.map((d) => (
              <label key={d.id} className="flex items-center gap-2">
                <input type="checkbox" checked={selected.includes(d.id)} onChange={() => toggle(d.id)} />
                <span className="truncate">{d.title}</span>
              </label>
            ))}
          </div>
        </details>
      )}
      <div className="flex items-end gap-2">
        <textarea
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            // 한글 입력 중(조합 중)의 Enter 는 글자 확정이므로 전송하지 않는다
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              void submit();
            }
          }}
          rows={2}
          maxLength={MAX_QUESTION_CHARS}
          disabled={disabled}
          aria-label="질문 입력"
          placeholder={disabled ? "먼저 '내 자료'에서 자료를 올려주세요" : "질문을 입력하세요 (Enter 전송, Shift+Enter 줄바꿈)"}
          className="min-h-[3.25rem] flex-1 resize-none rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-200 disabled:opacity-60 dark:border-zinc-700 dark:bg-zinc-900"
        />
        <button
          onClick={() => void submit()}
          disabled={!canSend}
          className="h-[3.25rem] shrink-0 rounded-lg bg-indigo-600 px-4 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          {sending ? "답변 중…" : "보내기"}
        </button>
      </div>
      <p className="mt-1 text-right text-xs text-zinc-400">
        {draft.length}/{MAX_QUESTION_CHARS}
      </p>
    </div>
  );
}
