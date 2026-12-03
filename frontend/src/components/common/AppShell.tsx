"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ThemeToggle } from "@/components/common/ThemeToggle";
import { useUser } from "@/hooks/useUser";

const NAV = [
  { href: "/dashboard", label: "대시보드" },
  { href: "/documents", label: "내 자료" },
  { href: "/study", label: "AI 질문" },
  { href: "/wrong-notes", label: "오답 노트" },
  { href: "/analytics", label: "학습 분석" },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, logout } = useUser();
  const pathname = usePathname();

  return (
    <div className="flex flex-1 flex-col">
      <div className="pad-binding" aria-hidden="true" />
      <header className="pad-header">
        {/* 모바일: 1행 로고+로그아웃, 2행 메뉴(글자가 중간에서 줄바꿈되지 않게). sm 이상: 한 줄 */}
        <div className="mx-auto flex w-full max-w-5xl flex-wrap items-center gap-x-6 gap-y-1 px-4 py-2 sm:h-14 sm:flex-nowrap sm:py-0">
          <Link
            href="/dashboard"
            className="font-hand whitespace-nowrap text-2xl font-bold leading-none"
          >
            LearnMate AI
          </Link>
          <nav className="order-last -mx-1 flex w-full gap-1 overflow-x-auto text-sm sm:order-none sm:mx-0 sm:w-auto sm:overflow-visible">
            {NAV.map((n) => {
              const active = pathname.startsWith(n.href);
              return (
                <Link
                  key={n.href}
                  href={n.href}
                  aria-current={active ? "page" : undefined}
                  className="nav-tab whitespace-nowrap"
                >
                  {n.label}
                </Link>
              );
            })}
          </nav>
          <div className="ml-auto flex items-center gap-3 text-sm">
            <ThemeToggle />
            <Link
              href="/account"
              aria-current={pathname.startsWith("/account") ? "page" : undefined}
              className="nav-tab whitespace-nowrap"
              title="계정 설정"
            >
              <span className="sm:hidden">계정</span>
              <span className="hidden sm:inline">{user ? `${user.nickname} 님` : "계정"}</span>
            </Link>
            <button
              onClick={logout}
              className="whitespace-nowrap rounded-lg border border-zinc-400 bg-white px-3 py-1.5 hover:bg-zinc-100"
            >
              로그아웃
            </button>
          </div>
        </div>
      </header>
      <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-8">
        {children}
      </main>
    </div>
  );
}
