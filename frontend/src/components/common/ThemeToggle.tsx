"use client";

import { useSyncExternalStore } from "react";

const KEY = "lm-theme";
type Theme = "paper" | "chalk";

function subscribe(cb: () => void) {
  const mo = new MutationObserver(cb);
  mo.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  return () => mo.disconnect();
}
function getTheme(): Theme {
  return document.documentElement.getAttribute("data-theme") === "chalk" ? "chalk" : "paper";
}

/** 아이보리(paper) ↔ 칠판(chalk) 전환 버튼. 선택은 이 브라우저에만 저장된다. */
export function ThemeToggle({ className = "" }: { className?: string }) {
  // html의 data-theme 속성이 진실의 원천이다 (깜빡임 방지 스크립트가 먼저 넣어 둔다)
  const theme = useSyncExternalStore(subscribe, getTheme, () => "paper" as Theme);

  function toggle() {
    const next: Theme = theme === "chalk" ? "paper" : "chalk";
    if (next === "chalk") document.documentElement.setAttribute("data-theme", "chalk");
    else document.documentElement.removeAttribute("data-theme");
    try {
      localStorage.setItem(KEY, next);
    } catch {
      /* 저장이 막혀 있어도 이번 화면에서는 바뀐다 */
    }
  }

  const toChalk = theme !== "chalk";
  return (
    <button
      type="button"
      onClick={toggle}
      className={`theme-toggle ${className}`}
      aria-label={toChalk ? "칠판 모드로 바꾸기" : "아이보리 모드로 바꾸기"}
      title={toChalk ? "칠판 모드" : "아이보리 모드"}
    >
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        {toChalk ? (
          <path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z" />
        ) : (
          <>
            <circle cx="12" cy="12" r="4" />
            <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
          </>
        )}
      </svg>
    </button>
  );
}
