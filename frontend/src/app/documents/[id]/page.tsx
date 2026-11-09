import { Suspense } from "react";
import { DocumentDetailView } from "@/components/documents/DocumentDetailView";

// useParams() 는 요청 시점에야 값이 정해지므로(Cache Components) Suspense 로 감싸 스트리밍한다
export default function DocumentDetailPage() {
  return (
    <Suspense
      fallback={<div className="mx-auto w-full max-w-5xl px-4 py-8 text-sm text-zinc-500">불러오는 중…</div>}
    >
      <DocumentDetailView />
    </Suspense>
  );
}
