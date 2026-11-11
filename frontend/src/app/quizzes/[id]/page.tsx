import { Suspense } from "react";
import { QuizDetailView } from "@/components/quizzes/QuizDetailView";

// useParams() 는 요청 시점에야 값이 정해지므로(Cache Components) Suspense 로 감싸 스트리밍한다
export default function QuizDetailPage() {
  return (
    <Suspense
      fallback={<div className="mx-auto w-full max-w-5xl px-4 py-8 text-sm text-zinc-500">불러오는 중…</div>}
    >
      <QuizDetailView />
    </Suspense>
  );
}
