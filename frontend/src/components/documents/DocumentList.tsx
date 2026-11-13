"use client";

import Link from "next/link";
import { useState } from "react";
import type { DocStatus, DocumentItem } from "@/types";

const BADGE: Record<DocStatus, { label: string; cls: string }> = {
  processing: {
    label: "처리 중",
    cls: "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300",
  },
  completed: {
    label: "완료",
    cls: "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300",
  },
  failed: { label: "실패", cls: "bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-300" },
};

function StatusBadge({ status }: { status: DocStatus }) {
  const b = BADGE[status];
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ${b.cls}`}>
      {status === "processing" && (
        <span className="h-2 w-2 animate-pulse rounded-full bg-amber-500" aria-hidden />
      )}
      {b.label}
    </span>
  );
}

function fmtDate(iso: string) {
  return new Date(iso).toLocaleString("ko-KR", { dateStyle: "medium", timeStyle: "short" });
}

function Row({
  doc,
  onDelete,
  onRetry,
}: {
  doc: DocumentItem;
  onDelete: (id: string) => void;
  onRetry: (id: string) => Promise<void>;
}) {
  const [confirming, setConfirming] = useState(false);
  const [retrying, setRetrying] = useState(false);
  return (
    <li className="flex flex-col gap-2 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
      <div className="min-w-0">
        <div className="flex items-center gap-2">
          {doc.status === "completed" ? (
            <Link
              href={`/documents/${doc.id}`}
              className="truncate font-medium hover:text-indigo-600 hover:underline"
              title={doc.title}
            >
              {doc.title}
            </Link>
          ) : (
            <span className="truncate font-medium" title={doc.title}>
              {doc.title}
            </span>
          )}
          <StatusBadge status={doc.status} />
        </div>
        <p className="mt-1 text-xs text-zinc-500">
          {doc.subject} · {doc.file_type.toUpperCase()} · {fmtDate(doc.created_at)}
          {doc.status === "completed" && ` · ${doc.chunk_count}개 조각`}
          {doc.summary_status === "completed" && " · 요약 있음"}
        </p>
        {doc.status === "failed" && doc.error_message && (
          <p className="mt-1 text-sm text-red-600 dark:text-red-400">{doc.error_message}</p>
        )}
        {doc.status === "failed" && !doc.can_retry && (
          <p className="mt-1 text-xs text-zinc-500">이 자료는 다시 시도해도 처리되지 않아요. 삭제한 뒤 파일을 확인해서 다시 올려 주세요.</p>
        )}
      </div>
      <div className="flex shrink-0 gap-2 text-sm">
        {doc.status === "completed" && !confirming && (
          <Link
            href={`/documents/${doc.id}`}
            className="rounded-lg border border-zinc-300 px-3 py-1.5 hover:bg-zinc-100 dark:border-zinc-700 dark:hover:bg-zinc-900"
          >
            열기
          </Link>
        )}
        {doc.status === "failed" && doc.can_retry && !confirming && (
          <button
            onClick={async () => {
              setRetrying(true);
              await onRetry(doc.id);
              setRetrying(false);
            }}
            disabled={retrying}
            aria-label={`${doc.title} 다시 시도`}
            className="rounded-lg bg-indigo-600 px-3 py-1.5 font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            {retrying ? "요청 중…" : "다시 시도"}
          </button>
        )}
        {confirming ? (
          <>
            <button
              onClick={() => onDelete(doc.id)}
              className="rounded-lg bg-red-600 px-3 py-1.5 font-medium text-white hover:bg-red-700"
            >
              삭제 확인
            </button>
            <button
              onClick={() => setConfirming(false)}
              className="rounded-lg border border-zinc-300 px-3 py-1.5 dark:border-zinc-700"
            >
              취소
            </button>
          </>
        ) : (
          <button
            onClick={() => setConfirming(true)}
            aria-label={`${doc.title} 삭제`}
            className="rounded-lg border border-zinc-300 px-3 py-1.5 hover:bg-zinc-100 dark:border-zinc-700 dark:hover:bg-zinc-900"
          >
            삭제
          </button>
        )}
      </div>
    </li>
  );
}

export function DocumentList({
  docs,
  onDelete,
  onRetry,
}: {
  docs: DocumentItem[] | null;
  onDelete: (id: string) => void;
  onRetry: (id: string) => Promise<void>;
}) {
  if (docs === null) {
    return (
      <div className="space-y-px overflow-hidden rounded-xl border border-zinc-200 dark:border-zinc-800" aria-busy>
        {[0, 1, 2].map((i) => (
          <div key={i} className="h-16 animate-pulse bg-zinc-100 dark:bg-zinc-900" />
        ))}
      </div>
    );
  }
  if (docs.length === 0) {
    return (
      <p className="rounded-xl border border-dashed border-zinc-300 p-10 text-center text-sm text-zinc-500 dark:border-zinc-700">
        아직 올린 자료가 없습니다. 위에서 첫 학습 자료를 올려보세요.
      </p>
    );
  }
  return (
    <ul className="divide-y divide-zinc-200 overflow-hidden rounded-xl border border-zinc-200 bg-white dark:divide-zinc-800 dark:border-zinc-800 dark:bg-zinc-950">
      {docs.map((d) => (
        <Row key={d.id} doc={d} onDelete={onDelete} onRetry={onRetry} />
      ))}
    </ul>
  );
}
