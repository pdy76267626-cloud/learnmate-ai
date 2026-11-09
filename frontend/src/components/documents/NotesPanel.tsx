"use client";

import { useState } from "react";
import type { useNotes } from "@/hooks/useNotes";
import { ApiError } from "@/lib/api";
import { MAX_NOTE_CHARS, type Note } from "@/types";

function msg(err: unknown) {
  return err instanceof ApiError ? err.message : "서버에 연결할 수 없습니다.";
}

function NoteForm({
  initialTitle = "",
  initialContent = "",
  submitLabel,
  onSubmit,
  onCancel,
}: {
  initialTitle?: string;
  initialContent?: string;
  submitLabel: string;
  onSubmit: (title: string, content: string) => Promise<void>;
  onCancel?: () => void;
}) {
  const [title, setTitle] = useState(initialTitle);
  const [content, setContent] = useState(initialContent);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const valid = title.trim().length > 0 && content.trim().length > 0 && content.length <= MAX_NOTE_CHARS;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!valid || busy) return;
    setBusy(true);
    setError(null);
    try {
      await onSubmit(title.trim(), content.trim());
      if (!onCancel) {
        setTitle("");
        setContent("");
      }
    } catch (err) {
      setError(msg(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-2">
      <input
        value={title}
        onChange={(e) => setTitle(e.target.value)}
        maxLength={255}
        placeholder="노트 제목"
        aria-label="노트 제목"
        className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-900"
      />
      <textarea
        value={content}
        onChange={(e) => setContent(e.target.value)}
        rows={5}
        placeholder="내용"
        aria-label="노트 내용"
        className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-900"
      />
      {error && (
        <p role="alert" className="text-sm text-red-600 dark:text-red-400">
          {error}
        </p>
      )}
      <div className="flex gap-2">
        <button
          type="submit"
          disabled={!valid || busy}
          className="rounded-lg bg-indigo-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          {busy ? "저장 중…" : submitLabel}
        </button>
        {onCancel && (
          <button
            type="button"
            onClick={onCancel}
            className="rounded-lg border border-zinc-300 px-3 py-1.5 text-sm dark:border-zinc-700"
          >
            취소
          </button>
        )}
      </div>
    </form>
  );
}

function NoteItem({
  note,
  onUpdate,
  onDelete,
}: {
  note: Note;
  onUpdate: (id: string, title: string, content: string) => Promise<unknown>;
  onDelete: (id: string) => Promise<void>;
}) {
  const [editing, setEditing] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (editing) {
    return (
      <li className="p-4">
        <NoteForm
          initialTitle={note.title}
          initialContent={note.content}
          submitLabel="수정 저장"
          onSubmit={async (t, c) => {
            await onUpdate(note.id, t, c);
            setEditing(false);
          }}
          onCancel={() => setEditing(false)}
        />
      </li>
    );
  }
  return (
    <li className="p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="flex items-center gap-2 font-medium">
            <span className="truncate">{note.title}</span>
            <span className="shrink-0 rounded-full bg-zinc-100 px-2 py-0.5 text-xs font-normal text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300">
              {note.note_type === "summary" ? "요약" : "메모"}
            </span>
          </p>
          <p className="mt-0.5 text-xs text-zinc-500">
            {new Date(note.updated_at).toLocaleString("ko-KR", { dateStyle: "medium", timeStyle: "short" })}
          </p>
        </div>
        <div className="flex shrink-0 gap-2 text-sm">
          {confirming ? (
            <>
              <button
                onClick={async () => {
                  try {
                    await onDelete(note.id);
                  } catch (err) {
                    setError(msg(err));
                    setConfirming(false);
                  }
                }}
                className="rounded-lg bg-red-600 px-3 py-1 font-medium text-white hover:bg-red-700"
              >
                삭제 확인
              </button>
              <button
                onClick={() => setConfirming(false)}
                className="rounded-lg border border-zinc-300 px-3 py-1 dark:border-zinc-700"
              >
                취소
              </button>
            </>
          ) : (
            <>
              <button
                onClick={() => setEditing(true)}
                aria-label={`${note.title} 수정`}
                className="rounded-lg border border-zinc-300 px-3 py-1 hover:bg-zinc-100 dark:border-zinc-700 dark:hover:bg-zinc-900"
              >
                수정
              </button>
              <button
                onClick={() => setConfirming(true)}
                aria-label={`${note.title} 삭제`}
                className="rounded-lg border border-zinc-300 px-3 py-1 hover:bg-zinc-100 dark:border-zinc-700 dark:hover:bg-zinc-900"
              >
                삭제
              </button>
            </>
          )}
        </div>
      </div>
      <p className="mt-2 whitespace-pre-wrap break-words text-sm text-zinc-700 dark:text-zinc-300">
        {note.content}
      </p>
      {error && (
        <p role="alert" className="mt-2 text-sm text-red-600 dark:text-red-400">
          {error}
        </p>
      )}
    </li>
  );
}

export function NotesPanel({ data }: { data: ReturnType<typeof useNotes> }) {
  const { notes, error, create, update, remove } = data;
  return (
    <section aria-labelledby="notes-h" className="space-y-4">
      <h2 id="notes-h" className="text-lg font-semibold">
        내 노트
      </h2>
      {error && (
        <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 dark:bg-red-950 dark:text-red-300">
          {error}
        </p>
      )}
      <div className="rounded-xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-950">
        <p className="mb-2 text-sm font-medium">새 메모 쓰기</p>
        <NoteForm submitLabel="메모 저장" onSubmit={async (t, c) => void (await create(t, c))} />
      </div>
      {notes === null ? (
        <div className="h-16 animate-pulse rounded-xl bg-zinc-100 dark:bg-zinc-900" aria-busy />
      ) : notes.length === 0 ? (
        <p className="rounded-xl border border-dashed border-zinc-300 p-6 text-center text-sm text-zinc-500 dark:border-zinc-700">
          아직 저장한 노트가 없습니다.
        </p>
      ) : (
        <ul className="divide-y divide-zinc-200 overflow-hidden rounded-xl border border-zinc-200 bg-white dark:divide-zinc-800 dark:border-zinc-800 dark:bg-zinc-950">
          {notes.map((n) => (
            <NoteItem key={n.id} note={n} onUpdate={update} onDelete={remove} />
          ))}
        </ul>
      )}
    </section>
  );
}
