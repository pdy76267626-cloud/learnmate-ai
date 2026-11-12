"use client";

import Link from "next/link";
import { useState } from "react";
import { AppShell } from "@/components/common/AppShell";
import { useAnalytics } from "@/hooks/useAnalytics";
import { ApiError } from "@/lib/api";
import type { Advice, ConceptStat, Stats } from "@/types";

export const pct = (x: number | null | undefined) => (x == null ? "–" : `${Math.round(x * 100)}%`);

function Kpi({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="rounded-xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-950">
      <p className="text-xs text-zinc-500">{label}</p>
      <p className="mt-1 text-2xl font-semibold tracking-tight">{value}</p>
      {hint && <p className="mt-0.5 text-xs text-zinc-500">{hint}</p>}
    </div>
  );
}

/** 막대 하나: 바닥에 붙은 얇은 막대 + 수치는 글자로(색에만 의존하지 않는다). */
export function Bar({ value, label }: { value: number; label: string }) {
  return (
    <div
      role="img"
      aria-label={label}
      title={label}
      className="h-2.5 w-full overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800"
    >
      <div className="h-full rounded-full bg-indigo-500 dark:bg-indigo-400" style={{ width: `${Math.max(value * 100, value > 0 ? 2 : 0)}%` }} />
    </div>
  );
}

export function ConceptRow({ c }: { c: ConceptStat }) {
  const text = `${c.concept}: ${c.attempts}문제 중 ${c.correct}문제 정답 (${pct(c.accuracy)})`;
  return (
    <li className="py-3">
      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-sm">
        <span className="flex items-center gap-2 break-all">
          <span className="font-medium">{c.concept}</span>
          {c.weak && (
            <span className="rounded-full bg-amber-50 px-2 py-0.5 text-xs text-amber-800 dark:bg-amber-950 dark:text-amber-300">
              <span aria-hidden>⚠ </span>취약
            </span>
          )}
          {!c.enough_data && (
            <span className="rounded-full bg-zinc-100 px-2 py-0.5 text-xs text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400">
              풀이가 적어 판정 보류
            </span>
          )}
        </span>
        <span className="text-zinc-600 dark:text-zinc-400">
          {c.correct}/{c.attempts} · <b className="text-zinc-900 dark:text-zinc-100">{pct(c.accuracy)}</b>
        </span>
      </div>
      <div className="mt-2">
        <Bar value={c.accuracy} label={text} />
      </div>
    </li>
  );
}

function Trend({ trend }: { trend: Stats["trend"] }) {
  if (trend.length === 0) return null;
  return (
    <section aria-labelledby="trend-h" className="mt-8">
      <h2 id="trend-h" className="mb-3 text-lg font-semibold">
        최근 퀴즈 점수
      </h2>
      <div className="rounded-xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-950">
        <ol className="flex h-40 items-end gap-2" aria-label="최근 퀴즈 점수 추이(오래된 순)">
          {trend.map((t, i) => {
            const label = `${i + 1}번째 풀이: ${t.score}/${t.total} (${pct(t.accuracy)}), ${new Date(t.submitted_at).toLocaleDateString("ko-KR")}`;
            return (
              <li key={t.attempt_set_id} className="flex h-full min-w-0 max-w-14 flex-1 flex-col justify-end" title={label} aria-label={label}>
                <span className="mb-1 text-center text-xs text-zinc-600 dark:text-zinc-400">{pct(t.accuracy)}</span>
                <div
                  className="w-full rounded-t-md bg-indigo-500 dark:bg-indigo-400"
                  style={{ height: `${Math.max(t.accuracy * 100, 2)}%` }}
                />
              </li>
            );
          })}
        </ol>
        <p className="mt-2 text-xs text-zinc-500">왼쪽이 오래된 풀이, 오른쪽이 가장 최근입니다. (오답 다시 풀기는 포함하지 않아요)</p>
      </div>
    </section>
  );
}

function AdvicePanel({
  stats,
  advice,
  onGenerate,
}: {
  stats: Stats;
  advice: Advice | null;
  onGenerate: () => Promise<Advice>;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const need = stats.thresholds.advice_min_answers;
  const enough = stats.overview.total_answers >= need;
  const noNew = advice !== null && !advice.stale;

  async function run() {
    setBusy(true);
    setError(null);
    try {
      await onGenerate();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "서버에 연결할 수 없습니다.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-labelledby="advice-h" className="mt-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="advice-h" className="text-lg font-semibold">
          AI 학습 조언
        </h2>
        <button
          onClick={run}
          disabled={busy || !enough || noNew}
          className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          {busy ? "조언 만드는 중…" : advice ? "조언 새로 받기" : "AI 조언 받기"}
        </button>
      </div>
      <p className="mt-1 text-xs text-zinc-500">
        위 통계 수치를 바탕으로 AI가 해석과 학습 방법을 알려줘요. 수치는 서버가 계산하고, AI는 조언만 해요.
      </p>
      {!enough && (
        <p className="mt-3 rounded-lg bg-zinc-50 px-3 py-2 text-sm text-zinc-600 dark:bg-zinc-900 dark:text-zinc-400">
          문제를 {need}개 이상 풀면 조언을 받을 수 있어요. (지금 {stats.overview.total_answers}개)
        </p>
      )}
      {enough && noNew && <p className="mt-3 text-xs text-zinc-500">새로 푼 문제가 생기면 조언을 새로 받을 수 있어요.</p>}
      {error && (
        <p role="alert" className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 dark:bg-red-950 dark:text-red-300">
          {error}
        </p>
      )}
      {advice && (
        <div className="mt-4 rounded-xl border border-indigo-200 bg-indigo-50/50 p-5 dark:border-indigo-900 dark:bg-indigo-950/40">
          <p className="break-words text-sm leading-relaxed">{advice.advice.summary}</p>
          {advice.advice.weak_points.length > 0 && (
            <>
              <h3 className="mt-4 text-sm font-semibold">약한 개념 보완법</h3>
              <ul className="mt-2 space-y-2 text-sm">
                {advice.advice.weak_points.map((w) => (
                  <li key={w.concept} className="break-words">
                    <b>{w.concept}</b> — {w.advice}
                  </li>
                ))}
              </ul>
            </>
          )}
          {advice.advice.next_steps.length > 0 && (
            <>
              <h3 className="mt-4 text-sm font-semibold">다음에 할 일</h3>
              <ol className="mt-2 list-decimal space-y-1 pl-5 text-sm">
                {advice.advice.next_steps.map((s, i) => (
                  <li key={i} className="break-words">
                    {s}
                  </li>
                ))}
              </ol>
            </>
          )}
          <p className="mt-4 text-xs text-zinc-500">
            {new Date(advice.generated_at).toLocaleString("ko-KR", { dateStyle: "medium", timeStyle: "short" })} 기준 ·{" "}
            {advice.answers_at_generation}문제까지 반영
            {advice.stale && " · 이후 새로 푼 문제가 있어요"}
          </p>
        </div>
      )}
    </section>
  );
}

export function AnalyticsView() {
  const { stats, advice, error, generateAdvice } = useAnalytics(true);
  const o = stats?.overview;

  return (
    <AppShell>
      <h1 className="text-2xl font-semibold tracking-tight">학습 분석</h1>
      <p className="mt-1 text-sm text-zinc-500">퀴즈 풀이 기록으로 계산한 내 학습 현황이에요.</p>

      {error && (
        <p role="alert" className="mt-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 dark:bg-red-950 dark:text-red-300">
          {error}
        </p>
      )}
      {!stats && !error && <p className="mt-8 text-sm text-zinc-500">불러오는 중…</p>}

      {stats && o && (
        <>
          {o.total_answers === 0 ? (
            <p className="mt-6 rounded-xl border border-dashed border-zinc-300 p-10 text-center text-sm text-zinc-500 dark:border-zinc-700">
              아직 푼 문제가 없어요. 자료에서 퀴즈를 만들어 풀면 여기에 통계가 쌓입니다.{" "}
              <Link href="/documents" className="text-indigo-600 hover:underline dark:text-indigo-400">
                내 자료로 가기
              </Link>
            </p>
          ) : (
            <>
              <div className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
                <Kpi label="푼 문제" value={`${o.total_answers}개`} hint={`${o.quiz_attempts}번 퀴즈 풀이`} />
                <Kpi label="전체 정답률" value={pct(o.accuracy)} hint={`${o.correct_answers}개 정답`} />
                <Kpi
                  label="다시 풀 오답"
                  value={`${o.open_wrong}개`}
                  hint={o.open_wrong > 0 ? "오답 노트에서 다시 풀기" : "모두 해결했어요"}
                />
                <Kpi label="퀴즈" value={`${o.quizzes}개`} hint={`자료 ${o.documents}개`} />
              </div>
              {o.open_wrong > 0 && (
                <p className="mt-3 text-sm">
                  <Link href="/wrong-notes" className="text-indigo-600 hover:underline dark:text-indigo-400">
                    오답 노트로 이동 →
                  </Link>
                </p>
              )}

              <Trend trend={stats.trend} />

              <section aria-labelledby="concept-h" className="mt-8">
                <h2 id="concept-h" className="text-lg font-semibold">
                  개념별 정답률
                </h2>
                <p className="mt-1 text-xs text-zinc-500">
                  {stats.thresholds.weak_min_attempts}문제 이상 풀고 정답률이 {pct(stats.thresholds.weak_accuracy)} 미만이면 &lsquo;취약&rsquo;으로 표시해요. 취약한 개념이 먼저 나와요.
                </p>
                <ul className="mt-3 divide-y divide-zinc-200 rounded-xl border border-zinc-200 bg-white px-4 dark:divide-zinc-800 dark:border-zinc-800 dark:bg-zinc-950">
                  {stats.concepts.map((c) => (
                    <ConceptRow key={c.concept} c={c} />
                  ))}
                </ul>
              </section>

              {stats.documents.length > 1 && (
                <section aria-labelledby="doc-h" className="mt-8">
                  <h2 id="doc-h" className="mb-3 text-lg font-semibold">
                    자료별 정답률
                  </h2>
                  <ul className="divide-y divide-zinc-200 rounded-xl border border-zinc-200 bg-white px-4 dark:divide-zinc-800 dark:border-zinc-800 dark:bg-zinc-950">
                    {stats.documents.map((d) => (
                      <li key={d.document_id ?? d.title} className="py-3">
                        <div className="flex justify-between gap-3 text-sm">
                          <span className="break-all font-medium">{d.title}</span>
                          <span className="shrink-0 text-zinc-600 dark:text-zinc-400">
                            {d.correct}/{d.attempts} · <b className="text-zinc-900 dark:text-zinc-100">{pct(d.accuracy)}</b>
                          </span>
                        </div>
                        <div className="mt-2">
                          <Bar value={d.accuracy} label={`${d.title}: ${d.attempts}문제 중 ${d.correct}문제 정답`} />
                        </div>
                      </li>
                    ))}
                  </ul>
                </section>
              )}
            </>
          )}

          <AdvicePanel stats={stats} advice={advice} onGenerate={generateAdvice} />
        </>
      )}
    </AppShell>
  );
}
