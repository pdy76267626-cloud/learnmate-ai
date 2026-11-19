"use client";

import Link from "next/link";
import { useState } from "react";
import { AppShell } from "@/components/common/AppShell";
import { useWrongNotes } from "@/hooks/useWrongNotes";
import { ApiError } from "@/lib/api";
import { randomOrders, remapResultItem, type Order } from "@/lib/shuffle";
import type { ResultItem, WrongNote, WrongState } from "@/types";

const LABELS = ["①", "②", "③", "④"];
const RETRY_MAX = 30; // 서버 한 번에 채점 상한과 같다

function msg(err: unknown) {
  return err instanceof ApiError ? err.message : "서버에 연결할 수 없습니다.";
}

function ErrorBox({ text }: { text: string }) {
  return (
    <p role="alert" className="mt-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 dark:bg-red-950 dark:text-red-300">
      {text}
    </p>
  );
}

function Source({ source }: { source: WrongNote["source"] }) {
  if (!source || !(source.document_title || source.page)) return null;
  return (
    <p className="mt-2 text-xs text-zinc-500">
      출처: {source.document_title ?? "자료"}
      {source.page ? ` · ${source.page}쪽` : ""}
    </p>
  );
}

function NoteCard({ n }: { n: WrongNote }) {
  return (
    <li className="rounded-xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
      <div className="flex items-start justify-between gap-3">
        <p className="break-words font-medium">{n.question_text}</p>
        <span className="shrink-0 rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
          {n.concept}
        </span>
      </div>
      <ul className="mt-3 space-y-2 text-sm">
        {n.options.map((o, j) => {
          const isCorrect = j === n.correct_answer;
          const isMine = j === n.last_selected;
          const cls = isCorrect
            ? "border-emerald-400 bg-emerald-50 dark:border-emerald-700 dark:bg-emerald-950"
            : isMine
              ? "border-red-400 bg-red-50 dark:border-red-800 dark:bg-red-950"
              : "border-zinc-200 dark:border-zinc-800";
          return (
            <li key={j} className={`flex items-start justify-between gap-3 rounded-lg border px-3 py-2 ${cls}`}>
              <span>
                <span className="mr-2 text-zinc-500">{LABELS[j]}</span>
                {o}
              </span>
              <span className="shrink-0 text-xs font-medium">
                {isCorrect && <span className="text-emerald-700 dark:text-emerald-300">정답</span>}
                {isCorrect && isMine && " · "}
                {isMine && (
                  <span className={isCorrect ? "text-emerald-700 dark:text-emerald-300" : "text-red-700 dark:text-red-300"}>
                    최근 선택
                  </span>
                )}
              </span>
            </li>
          );
        })}
      </ul>
      {n.explanation && (
        <p className="mt-3 rounded-lg bg-zinc-50 px-3 py-2 text-sm text-zinc-700 dark:bg-zinc-900 dark:text-zinc-300">
          <b>해설</b> {n.explanation}
        </p>
      )}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-zinc-500">
        <span>
          {n.attempt_count}번 풀어 {n.wrong_count}번 틀렸어요
          {n.resolved && <span className="ml-2 rounded-full bg-emerald-50 px-2 py-0.5 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">해결됨</span>}
        </span>
        <Link href={`/quizzes/${n.quiz_id}`} className="hover:underline">
          {n.quiz_title} 열기
        </Link>
      </div>
      <Source source={n.source} />
    </li>
  );
}

function RetrySolver({
  items,
  onSubmit,
  onCancel,
}: {
  items: WrongNote[];
  onSubmit: (answers: { question_id: string; selected: number }[], orders: Record<string, Order>) => Promise<void>;
  onCancel: () => void;
}) {
  const [picked, setPicked] = useState<Record<string, number>>({});
  // 다시 풀기는 매번 보기 순서를 섞어서 보여준다 (위치로 외우는 것 방지). 채점은 원래 보기 번호로 한다.
  const [orders] = useState(() => randomOrders(items.map((q) => ({ id: q.question_id, n: q.options.length }))));
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const answered = items.filter((q) => picked[q.question_id] !== undefined).length;
  const all = answered === items.length;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!all || submitting) return;
    setSubmitting(true);
    setError(null);
    try {
      await onSubmit(
        items.map((q) => ({ question_id: q.question_id, selected: orders[q.question_id][picked[q.question_id]] })),
        orders,
      );
    } catch (err) {
      setError(msg(err));
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={submit}>
      <ol className="space-y-6">
        {items.map((q, i) => (
          <li key={q.question_id} className="rounded-xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
            <fieldset>
              <legend className="w-full">
                <span className="flex items-start justify-between gap-3">
                  <span className="break-words font-medium">
                    <span className="mr-2 text-indigo-600 dark:text-indigo-400">{i + 1}.</span>
                    {q.question_text}
                  </span>
                  <span className="shrink-0 rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                    {q.concept}
                  </span>
                </span>
              </legend>
              <div className="mt-3 space-y-2 text-sm">
                {orders[q.question_id].map((k, j) => (
                  <label
                    key={j}
                    className={`flex cursor-pointer items-start gap-3 rounded-lg border px-3 py-2 hover:bg-zinc-50 dark:hover:bg-zinc-900 ${
                      picked[q.question_id] === j
                        ? "border-indigo-500 bg-indigo-50 dark:border-indigo-500 dark:bg-indigo-950"
                        : "border-zinc-200 dark:border-zinc-800"
                    }`}
                  >
                    <input
                      type="radio"
                      name={`r-${q.question_id}`}
                      checked={picked[q.question_id] === j}
                      onChange={() => setPicked((p) => ({ ...p, [q.question_id]: j }))}
                      className="mt-1"
                    />
                    <span>
                      <span className="mr-2 text-zinc-500">{LABELS[j]}</span>
                      {q.options[k]}
                    </span>
                  </label>
                ))}
              </div>
            </fieldset>
          </li>
        ))}
      </ol>
      {error && <ErrorBox text={error} />}
      <div className="sticky bottom-0 mt-6 flex items-center justify-between gap-3 border-t border-zinc-200 bg-white/90 py-3 backdrop-blur dark:border-zinc-800 dark:bg-zinc-950/90">
        <button type="button" onClick={onCancel} className="rounded-lg border border-zinc-300 px-4 py-2 text-sm hover:bg-zinc-100 dark:border-zinc-700 dark:hover:bg-zinc-900">
          그만두기
        </button>
        <p className="text-sm text-zinc-600 dark:text-zinc-400" aria-live="polite">
          {all ? "모든 문제에 답했어요." : `${answered} / ${items.length} 문제에 답했어요`}
        </p>
        <button
          type="submit"
          disabled={!all || submitting}
          className="rounded-lg bg-indigo-600 px-5 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          {submitting ? "채점 중…" : "제출하고 채점하기"}
        </button>
      </div>
    </form>
  );
}

function RetryResultView({ score, total, items, onDone }: { score: number; total: number; items: ResultItem[]; onDone: () => void }) {
  return (
    <div>
      <div role="status" className="rounded-xl border border-indigo-200 bg-indigo-50 p-5 dark:border-indigo-900 dark:bg-indigo-950">
        <p className="text-sm text-indigo-700 dark:text-indigo-300">다시 풀기 결과</p>
        <p className="mt-1 text-3xl font-semibold text-indigo-900 dark:text-indigo-100">
          {score} / {total}
        </p>
        <p className="mt-1 text-sm text-indigo-800 dark:text-indigo-200">
          {score === total ? "모두 맞혔어요! 해결됨으로 옮겨졌어요." : `${score}문제가 해결됨으로 옮겨졌어요. 틀린 문제는 오답 노트에 남아 있어요.`}
        </p>
        <button onClick={onDone} className="mt-4 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700">
          오답 노트로 돌아가기
        </button>
      </div>
      <ol className="mt-6 space-y-6">
        {items.map((it, i) => (
          <li
            key={it.question_id}
            className={`rounded-xl border bg-white p-5 dark:bg-zinc-950 ${it.is_correct ? "border-emerald-300 dark:border-emerald-800" : "border-red-300 dark:border-red-900"}`}
          >
            <p className="break-words font-medium">
              <span className="mr-2">{it.is_correct ? "⭕" : "❌"}</span>
              {i + 1}. {it.question_text}
            </p>
            <ul className="mt-3 space-y-2 text-sm">
              {it.options.map((o, j) => {
                const isCorrect = j === it.correct_answer;
                const isMine = j === it.selected;
                const cls = isCorrect
                  ? "border-emerald-400 bg-emerald-50 dark:border-emerald-700 dark:bg-emerald-950"
                  : isMine
                    ? "border-red-400 bg-red-50 dark:border-red-800 dark:bg-red-950"
                    : "border-zinc-200 dark:border-zinc-800";
                return (
                  <li key={j} className={`flex items-start justify-between gap-3 rounded-lg border px-3 py-2 ${cls}`}>
                    <span>
                      <span className="mr-2 text-zinc-500">{LABELS[j]}</span>
                      {o}
                    </span>
                    <span className="shrink-0 text-xs font-medium">
                      {isCorrect && "정답"}
                      {isCorrect && isMine && " · "}
                      {isMine && "내 선택"}
                    </span>
                  </li>
                );
              })}
            </ul>
            {it.explanation && (
              <p className="mt-3 rounded-lg bg-zinc-50 px-3 py-2 text-sm text-zinc-700 dark:bg-zinc-900 dark:text-zinc-300">
                <b>해설</b> {it.explanation}
              </p>
            )}
          </li>
        ))}
      </ol>
    </div>
  );
}

type Mode = { kind: "list" } | { kind: "retry"; items: WrongNote[] } | { kind: "result"; score: number; total: number; items: ResultItem[] };

export function WrongNotesView() {
  const [state, setState] = useState<WrongState>("open");
  const [concept, setConcept] = useState("");
  const [mode, setMode] = useState<Mode>({ kind: "list" });
  const { data, loading, error, retry } = useWrongNotes(state, concept);

  const tab = (s: WrongState, label: string, count: number | undefined) => (
    <button
      role="tab"
      aria-selected={state === s}
      onClick={() => setState(s)}
      className={`rounded-lg px-4 py-2 text-sm ${
        state === s ? "bg-indigo-50 font-medium text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300" : "text-zinc-600 hover:bg-zinc-100 dark:text-zinc-400 dark:hover:bg-zinc-900"
      }`}
    >
      {label} {count !== undefined && <span className="ml-1 text-xs">({count})</span>}
    </button>
  );

  const retryable = state === "open" ? (data?.items ?? []).slice(0, RETRY_MAX) : [];

  return (
    <AppShell>
      <h1 className="text-2xl font-semibold tracking-tight">오답 노트</h1>
      <p className="mt-1 text-sm text-zinc-500">퀴즈에서 틀린 문제가 자동으로 모입니다. 다시 풀어서 맞히면 &lsquo;해결됨&rsquo;으로 옮겨져요.</p>

      {mode.kind === "retry" ? (
        <div className="mt-6">
          <RetrySolver
            items={mode.items}
            onCancel={() => setMode({ kind: "list" })}
            onSubmit={async (answers, orders) => {
              const r = await retry(answers);
              const items = r.items.map((it) => remapResultItem(it, orders[it.question_id]));
              setMode({ kind: "result", score: r.score, total: r.total, items });
              window.scrollTo({ top: 0 });
            }}
          />
        </div>
      ) : mode.kind === "result" ? (
        <div className="mt-6">
          <RetryResultView score={mode.score} total={mode.total} items={mode.items} onDone={() => setMode({ kind: "list" })} />
        </div>
      ) : (
        <>
          <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
            <div role="tablist" aria-label="오답 상태" className="flex gap-1">
              {tab("open", "다시 풀 문제", data?.counts.open)}
              {tab("resolved", "해결됨", data?.counts.resolved)}
            </div>
            <div className="flex items-center gap-3">
              {data && data.concepts.length > 0 && (
                <label className="flex items-center gap-2 text-sm">
                  <span className="text-zinc-500">개념</span>
                  <select
                    value={concept}
                    onChange={(e) => setConcept(e.target.value)}
                    className="rounded-lg border border-zinc-300 bg-white px-2 py-1.5 dark:border-zinc-700 dark:bg-zinc-900"
                  >
                    <option value="">전체</option>
                    {data.concepts.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              {state === "open" && retryable.length > 0 && (
                <button
                  onClick={() => setMode({ kind: "retry", items: retryable })}
                  className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
                >
                  이 {retryable.length}문제 다시 풀기
                </button>
              )}
            </div>
          </div>

          {error && <ErrorBox text={error} />}
          {!data && !error && <p className="mt-8 text-sm text-zinc-500">불러오는 중…</p>}

          {data && data.items.length === 0 && (
            <p className="mt-6 rounded-xl border border-dashed border-zinc-300 p-10 text-center text-sm text-zinc-500 dark:border-zinc-700">
              {data.counts.open + data.counts.resolved === 0
                ? "아직 틀린 문제가 없어요. 퀴즈를 풀면 틀린 문제가 여기에 모입니다."
                : state === "open"
                  ? "다시 풀 문제가 없어요. 잘하고 있어요! 🎉"
                  : "아직 해결된 문제가 없어요."}
            </p>
          )}

          {data && data.items.length > 0 && (
            <>
              {state === "open" && data.total > RETRY_MAX && (
                <p className="mt-3 text-xs text-zinc-500">
                  한 번에 최대 {RETRY_MAX}문제까지 다시 풀 수 있어요. 많이 틀린 문제부터 담깁니다.
                </p>
              )}
              <ul aria-busy={loading} className={`mt-6 space-y-5 ${loading ? "opacity-60" : ""}`}>
                {data.items.map((n) => (
                  <NoteCard key={n.question_id} n={n} />
                ))}
              </ul>
            </>
          )}
        </>
      )}
    </AppShell>
  );
}
