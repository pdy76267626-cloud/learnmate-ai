"use client";

import { useState } from "react";
import { AppShell } from "@/components/common/AppShell";
import { DocumentList } from "@/components/documents/DocumentList";
import { UploadForm } from "@/components/documents/UploadForm";
import { useDocuments } from "@/hooks/useDocuments";
import { SUBJECTS } from "@/types";

export function DocumentsView() {
  const { docs, error, upload, remove, retry } = useDocuments();
  const [filter, setFilter] = useState<string>("전체");
  const shown = docs && filter !== "전체" ? docs.filter((d) => d.subject === filter) : docs;

  return (
    <AppShell>
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold tracking-tight">내 자료</h1>
        <label className="text-sm">
          <span className="sr-only">과목 필터</span>
          <select
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            className="rounded-lg border border-zinc-300 bg-white px-3 py-1.5 dark:border-zinc-700 dark:bg-zinc-900"
          >
            {["전체", ...SUBJECTS].map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>
      </div>

      <div className="mt-6 space-y-6">
        <UploadForm
          onUpload={async (file, subject) => {
            await upload(file, subject);
            setFilter("전체"); // 필터에 가려 방금 올린 문서가 안 보이는 일 방지
          }}
        />
        {error && (
          <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 dark:bg-red-950 dark:text-red-300">
            {error}
          </p>
        )}
        <DocumentList docs={shown} onDelete={remove} onRetry={retry} />
      </div>
    </AppShell>
  );
}
