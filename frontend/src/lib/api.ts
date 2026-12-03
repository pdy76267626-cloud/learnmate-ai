export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

function toMessage(detail: unknown, status: number): string {
  if (typeof detail === "string") return detail;
  // FastAPI 검증 오류(422): [{ loc, msg }, ...]
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0] as { loc?: string[]; msg?: string };
    const field = first.loc?.[first.loc.length - 1];
    return field ? `${field}: ${first.msg}` : (first.msg ?? "요청이 올바르지 않습니다.");
  }
  // JSON 본문이 없는 오류 = 대개 백엔드에 연결하지 못했거나 서버 내부 오류
  return status >= 500
    ? `서버에 연결할 수 없거나 내부 오류가 발생했습니다. (HTTP ${status}) 백엔드가 실행 중인지 확인하세요.`
    : `요청 처리 중 오류가 발생했습니다. (HTTP ${status})`;
}

/** 무료 서버는 한동안 안 쓰면 잠들어서 첫 요청이 오래 걸린다. 이 시간이 지나도 응답이 없으면 안내를 띄운다. */
export const SLOW_AFTER_MS = 4000;
export const SLOW_EVENT = "lm:slow-request";

function notifySlow(delta: 1 | -1) {
  if (typeof window !== "undefined") window.dispatchEvent(new CustomEvent(SLOW_EVENT, { detail: delta }));
}

/** 로그인 화면을 보는 동안 서버를 미리 깨운다 (응답은 쓰지 않는다). */
export function warmUpServer() {
  fetch("/api/v1/health", { cache: "no-store" }).catch(() => {});
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  let slow = false;
  const timer = setTimeout(() => {
    slow = true;
    notifySlow(1);
  }, SLOW_AFTER_MS);
  try {
    return await request<T>(path, init);
  } finally {
    clearTimeout(timer);
    if (slow) notifySlow(-1);
  }
}

async function request<T>(path: string, init: RequestInit): Promise<T> {
  const res = await fetch(`/api/v1${path}`, {
    ...init,
    credentials: "same-origin",
    headers: {
      ...(init.body && !(init.body instanceof FormData)
        ? { "Content-Type": "application/json" }
        : {}),
      ...init.headers,
    },
  });
  if (!res.ok) {
    let detail: unknown;
    try {
      detail = (await res.json()).detail;
    } catch {}
    throw new ApiError(res.status, toMessage(detail, res.status));
  }
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
}
