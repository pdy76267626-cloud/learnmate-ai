"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import type { User } from "@/types";

/** 현재 로그인 사용자. 401이면 /login 으로 이동한다. */
export function useUser() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);

  useEffect(() => {
    let cancelled = false;
    api<User>("/auth/me")
      .then((u) => !cancelled && setUser(u))
      .catch((err) => {
        if (err instanceof ApiError && err.status === 401) router.replace("/login");
      });
    return () => {
      cancelled = true;
    };
  }, [router]);

  async function logout() {
    await api("/auth/logout", { method: "POST" });
    router.replace("/login");
    router.refresh();
  }

  return { user, logout };
}
