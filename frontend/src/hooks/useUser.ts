"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import type { User } from "@/types";

// 화면마다 /auth/me 를 다시 부르면 이동할 때마다 서버 왕복이 한 번씩 늘어난다.
// 같은 탭 안에서는 결과를 잠깐(60초) 재사용하고, 동시에 여러 곳에서 물어도 요청은 한 번만 보낸다.
const ME_TTL_MS = 60_000;
let meCache: { promise: Promise<User>; at: number } | null = null;

function fetchMe(): Promise<User> {
  if (meCache && Date.now() - meCache.at < ME_TTL_MS) return meCache.promise;
  const promise = api<User>("/auth/me");
  const entry = { promise, at: Date.now() };
  meCache = entry;
  promise.catch(() => {
    if (meCache === entry) meCache = null; // 실패(401 등)는 저장하지 않는다
  });
  return promise;
}

/** 현재 로그인 사용자. 401이면 /login 으로 이동한다. */
export function useUser() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchMe()
      .then((u) => !cancelled && setUser(u))
      .catch((err) => {
        if (err instanceof ApiError && err.status === 401) router.replace("/login");
      });
    return () => {
      cancelled = true;
    };
  }, [router]);

  async function logout() {
    meCache = null;
    await api("/auth/logout", { method: "POST" });
    router.replace("/login");
    router.refresh();
  }

  return { user, logout };
}
