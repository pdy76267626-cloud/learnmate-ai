"use client";

import Link from "next/link";
import { Bar, pct } from "@/components/analytics/AnalyticsView";
import { AppShell } from "@/components/common/AppShell";
import { useAnalytics } from "@/hooks/useAnalytics";
import { useUser } from "@/hooks/useUser";

const ICONS = {
  docs: "M6 3h9l5 5v13H6zM14 3v6h6M9 13h8M9 17h6",
  chat: "M4 5h16v11H9l-5 4zM8 9.5h8M8 12.5h5",
  wrong: "M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3zM9 9l5 5M14 9l-5 5",
  chart: "M4 20V4M4 20h16M8 16v-5M13 16V8M18 16v-9",
  arrow: "M9 6l6 6-6 6",
};

function Icon({ d }: { d: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={d} />
    </svg>
  );
}

const CARD =
  "block rounded-xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950";

function Feature({
  href,
  icon,
  title,
  children,
  wide,
}: {
  href: string;
  icon: string;
  title: string;
  children: React.ReactNode;
  wide?: boolean;
}) {
  return (
    <Link href={href} className={`${CARD} ${wide ? "sm:col-span-2" : ""}`}>
      <div className="feature">
        <span className="icon-badge">
          <Icon d={icon} />
        </span>
        <div className="min-w-0 flex-1">
          <h2 className="text-base font-semibold">{title}</h2>
          <div className="mt-1 text-sm text-zinc-500">{children}</div>
        </div>
        <span className="go h-5 w-5">
          <Icon d={ICONS.arrow} />
        </span>
      </div>
    </Link>
  );
}

export function DashboardShell() {
  const { user } = useUser();
  const { stats } = useAnalytics(false);
  const o = stats?.overview;
  const weak = (stats?.concepts ?? []).filter((c) => c.weak).slice(0, 3);
  const hasData = !!o && o.total_answers > 0;
  return (
    <AppShell>
      <div className="dash-hello">
        <h1 className="text-3xl">대시보드</h1>
        <p className="text-sm text-zinc-500">
          {user ? `${user.nickname} 님, 오늘도 차근차근 해봐요.` : ""}
        </p>
      </div>

      <div className="stat-row mt-5" aria-label="학습 요약">
        <div className="stat">
          <p className="label">푼 문제</p>
          <p className="value">
            {hasData ? o!.total_answers : "-"}
            <small>개</small>
          </p>
        </div>
        <div className="stat">
          <p className="label">정답률</p>
          <p className="value">{hasData ? pct(o!.accuracy) : "-"}</p>
        </div>
        <div className="stat">
          <p className="label">다시 풀 오답</p>
          <p className="value">
            {hasData ? o!.open_wrong : "-"}
            <small>개</small>
          </p>
        </div>
      </div>

      <div className="mt-6 grid gap-4 sm:grid-cols-2">
        <Feature href="/documents" icon={ICONS.docs} title="내 자료">
          학습 자료(PDF, TXT)를 올리고 처리 상태를 확인합니다.
        </Feature>
        <Feature href="/study" icon={ICONS.chat} title="AI 질문">
          올린 자료에 대해 질문하면 근거와 출처(문서·페이지)와 함께 답합니다.
        </Feature>
        <Feature href="/wrong-notes" icon={ICONS.wrong} title="오답 노트">
          퀴즈에서 틀린 문제를 모아 다시 풀고, 맞히면 해결됨으로 옮깁니다.
        </Feature>
        <Feature href="/analytics" icon={ICONS.chart} title="학습 분석">
          {hasData ? (
            weak.length > 0 ? (
              <ul className="space-y-2" aria-label="취약 개념">
                {weak.map((c) => (
                  <li key={c.concept}>
                    <div className="flex justify-between gap-3">
                      <span className="break-all">{c.concept}</span>
                      <span className="shrink-0">{pct(c.accuracy)}</span>
                    </div>
                    <div className="mt-1">
                      <Bar
                        value={c.accuracy}
                        label={`${c.concept}: ${c.attempts}문제 중 ${c.correct}문제 정답`}
                      />
                    </div>
                  </li>
                ))}
              </ul>
            ) : (
              "지금은 취약한 개념이 없어요."
            )
          ) : stats ? (
            "퀴즈를 풀면 정답률과 취약 개념, AI 학습 조언이 여기에 나타납니다."
          ) : (
            "불러오는 중…"
          )}
        </Feature>
      </div>
    </AppShell>
  );
}
