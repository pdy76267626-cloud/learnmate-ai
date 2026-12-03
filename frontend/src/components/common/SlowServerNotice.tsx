"use client";

import { useEffect, useState } from "react";
import { SLOW_EVENT } from "@/lib/api";

/** 요청이 오래 걸릴 때만 나타나는 안내. (무료 서버가 잠에서 깨는 중일 가능성이 가장 크다) */
export function SlowServerNotice() {
  const [count, setCount] = useState(0);

  useEffect(() => {
    const onSlow = (e: Event) => setCount((c) => Math.max(0, c + (e as CustomEvent<number>).detail));
    window.addEventListener(SLOW_EVENT, onSlow);
    return () => window.removeEventListener(SLOW_EVENT, onSlow);
  }, []);

  if (count === 0) return null;
  return (
    <div
      role="status"
      className="fixed bottom-4 left-1/2 z-40 w-[calc(100%-2rem)] max-w-md -translate-x-1/2 rounded-xl border border-zinc-300 bg-white px-4 py-3 text-sm shadow-lg"
    >
      <p className="font-medium">서버를 깨우는 중이에요 ☕</p>
      <p className="mt-0.5 text-zinc-500">
        무료 서버라 오랜만에 접속하면 처음 한 번 최대 1분쯤 걸릴 수 있어요. 잠시만 기다려 주세요.
      </p>
    </div>
  );
}
