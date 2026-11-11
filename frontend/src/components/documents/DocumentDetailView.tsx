"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { AppShell } from "@/components/common/AppShell";
import { NotesPanel } from "@/components/documents/NotesPanel";
import { QuizPanel } from "@/components/documents/QuizPanel";
import { useDocumentDetail } from "@/hooks/useDocumentDetail";
import { useNotes } from "@/hooks/useNotes";
import { useQuizzes } from "@/hooks/useQuizzes";
import { ApiError } from "@/lib/api";
import type { DocumentDetail } from "@/types";

function SummaryPanel({
  doc,
  onRequest,
  onSaveNote,
}: {
  doc: DocumentDetail;
  onRequest: () => Promise<void>;
  onSaveNote: () => Promise<void>;
}) {
  const [starting, setStarting] = useState(false);
  const [saved, setSaved] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const processing = doc.summary_status === "processing";
  const canSummarize = doc.status === "completed";

  async function start() {
    setStarting(true);
    setSaved(false);
    try {
      await onRequest();
    } finally {
      setStarting(false);
    }
  }

  async function save() {
    setSaveError(null);
    try {
      await onSaveNote();
      setSaved(true);
    } catch (err) {
      setSaveError(err instanceof ApiError ? err.message : "서버에 연결할 수 없습니다.");
    }
  }

  return (
    <section aria-labelledby="summary-h" className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="summary-h" className="text-lg font-semibold">
          AI 요약
        </h2>
        <div className="flex gap-2 text-sm">
          {doc.summary && !processing && (
            <button
              onClick={save}
              disabled={saved}
              className="rounded-lg border border-zinc-300 px-3 py-1.5 hover:bg-zinc-100 disabled:opacity-60 dark:border-zinc-700 dark:hover:bg-zinc-900"
            >
              {saved ? "노트에 저장됨 ✓" : "요약을 노트로 저장"}
            </button>
          )}
          <button
            onClick={start}
            disabled={!canSummarize || processing || starting}
            className="rounded-lg bg-indigo-600 px-3 py-1.5 font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {processing || starting ? "요약 만드는 중…" : doc.summary ? "다시 만들기" : "AI 요약 만들기"}
          </button>
        </div>
      </div>

      {!canSummarize && (
        <p className="text-sm text-zinc-500">처리가 완료된 자료만 요약할 수 있습니다.</p>
      )}
      {processing && (
        <p role="status" className="flex items-center gap-2 text-sm text-amber-700 dark:text-amber-300">
          <span className="h-2 w-2 animate-pulse rounded-full bg-amber-500" aria-hidden />
          자료 길이에 따라 최대 1~2분 걸릴 수 있어요. 이 화면을 열어 두세요.
        </p>
      )}
      {doc.summary_status === "failed" && doc.summary_error && (
        <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 dark:bg-red-950 dark:text-red-300">
          {doc.summary_error}
          {doc.summary && " (아래는 이전에 만든 요약입니다.)"}
        </p>
      )}
      {saveError && (
        <p role="alert" className="text-sm text-red-600 dark:text-red-400">
          {saveError}
        </p>
      )}

      {doc.summary ? (
        <div className="whitespace-pre-wrap break-words rounded-xl border border-zinc-200 bg-white p-5 text-sm leading-relaxed dark:border-zinc-800 dark:bg-zinc-950">
          {doc.summary}
        </div>
      ) : (
        canSummarize &&
        !processing && (
          <p className="rounded-xl border border-dashed border-zinc-300 p-6 text-center text-sm text-zinc-500 dark:border-zinc-700">
            아직 요약이 없습니다. 버튼을 눌러 요약과 핵심 개념을 만들어 보세요.
          </p>
        )
      )}

      {doc.concepts.length > 0 && (
        <div>
          <h3 className="mb-2 text-sm font-medium text-zinc-600 dark:text-zinc-400">핵심 개념</h3>
          <ul className="flex flex-wrap gap-2">
            {doc.concepts.map((c) => (
              <li
                key={c}
                className="rounded-full bg-indigo-50 px-3 py-1 text-sm text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300"
              >
                {c}
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}

export function DocumentDetailView() {
  const params = useParams<{ id: string }>();
  const id = params.id;
  const { doc, notFound, error, requestSummary } = useDocumentDetail(id);
  const notes = useNotes(id);
  const quizzes = useQuizzes(id);

  return (
    <AppShell>
      <Link href="/documents" className="text-sm text-zinc-500 hover:underline">
        ← 내 자료
      </Link>

      {notFound ? (
        <p className="mt-6 rounded-xl border border-dashed border-zinc-300 p-10 text-center text-sm text-zinc-500 dark:border-zinc-700">
          자료를 찾을 수 없습니다. 삭제되었거나 접근할 수 없는 자료입니다.
        </p>
      ) : (
        <>
          <h1 className="mt-2 break-words text-2xl font-semibold tracking-tight">
            {doc ? doc.title : <span className="inline-block h-8 w-64 animate-pulse rounded bg-zinc-100 dark:bg-zinc-900" />}
          </h1>
          {doc && (
            <p className="mt-1 text-sm text-zinc-500">
              {doc.subject} · {doc.file_type.toUpperCase()}
              {doc.status === "completed" && ` · ${doc.chunk_count}개 조각`}
            </p>
          )}
          {error && (
            <p role="alert" className="mt-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 dark:bg-red-950 dark:text-red-300">
              {error}
            </p>
          )}
          <div className="mt-8 space-y-10">
            {doc && (
              <SummaryPanel
                doc={doc}
                onRequest={requestSummary}
                onSaveNote={async () => {
                  await notes.create(`${doc.title} 요약`, doc.summary ?? "", "summary");
                }}
              />
            )}
            {doc && <QuizPanel doc={doc} data={quizzes} />}
            <NotesPanel data={notes} />
          </div>
        </>
      )}
    </AppShell>
  );
}
